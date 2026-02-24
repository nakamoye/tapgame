# Tap Game with Modern UI + Background + Click Effects at Touch (Kivy, Android/iOS)
# ------------------------------------------------------------------------------
# Click sparks now spawn exactly at the touch position
# ------------------------------------------------------------------------------

import json
import os
import random
import time

from kivy.app import App
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.button import Button
from kivy.uix.progressbar import ProgressBar
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.properties import NumericProperty, BooleanProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.animation import Animation
from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.core.audio import SoundLoader

Window.size = (360, 640)

LEVEL_THRESHOLDS = [2500, 5000]
SAVE_FILE = "save.json"


class Spark(FloatLayout):
    def __init__(self, x, y, color=(1,1,0.3), **kwargs):
        super().__init__(**kwargs)
        size = random.randint(6, 12)
        with self.canvas:
            Color(*color, 0.9)
            self.dot = Ellipse(pos=(x, y), size=(size, size))

        dx = random.uniform(-40, 40)
        dy = random.uniform(20, 80)
        anim = Animation(x=x+dx, y=y+dy, opacity=0, d=0.4)
        anim.bind(on_complete=lambda *_: self.parent.remove_widget(self))
        anim.start(self)


class TappableImage(ButtonBehavior, Image):
    pass


class GlassPanel(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(1, 1, 1, 0.15)
            self.bg = RoundedRectangle(radius=[20])
        self.bind(pos=self.update_rect, size=self.update_rect)

    def update_rect(self, *args):
        self.bg.pos = self.pos
        self.bg.size = self.size


class ShopPopup(Popup):
    def __init__(self, game, **kwargs):
        super().__init__(title="Shop", size_hint=(0.85, 0.7), **kwargs)
        self.game = game
        self.build_ui()

    def build_ui(self):
        layout = BoxLayout(orientation="vertical", spacing=15, padding=15)
        lvl = self.game.level

        if lvl == 0:
            auto_price = 50
            olig_price = 150
        else:
            auto_price = 100
            olig_price = 300

        def mkbtn(text, cb):
            b = Button(text=text, size_hint_y=None, height=60,
                       background_normal="", background_color=(0.2,0.6,1,0.9))
            b.bind(on_press=cb)
            return b

        layout.add_widget(mkbtn(f"Auto Clicker ({auto_price})",
                                lambda *_: self.game.buy_auto_clicker(auto_price,1)))
        layout.add_widget(mkbtn(f"Oligarch ({olig_price})",
                                lambda *_: self.game.buy_oligarch(olig_price)))

        if lvl >= 1:
            layout.add_widget(mkbtn("Auto Clicker x2 (200)",
                                    lambda *_: self.game.buy_auto_clicker(200,2)))

        self.content = layout


class TapGame(FloatLayout):
    taps = NumericProperty(0)
    coins = NumericProperty(0)
    level = NumericProperty(0)
    oligarch_active = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.bg = Image(source="phon.png", allow_stretch=True, keep_ratio=False)
        self.add_widget(self.bg)

        hud = GlassPanel(orientation="horizontal", padding=10, spacing=10,
                         size_hint=(0.92, 0.12), pos_hint={"center_x":0.5, "top":0.98})

        self.level_label = Label(text="Lv 0", font_size=18)
        self.tap_label = Label(text="0 taps", font_size=18)
        self.coin_label = Label(text="0 coins", font_size=18)

        hud.add_widget(self.level_label)
        hud.add_widget(self.tap_label)
        hud.add_widget(self.coin_label)
        self.add_widget(hud)

        self.progress = ProgressBar(max=LEVEL_THRESHOLDS[0], value=0,
                                    size_hint=(0.9,0.03),
                                    pos_hint={"center_x":0.5, "top":0.83})
        self.add_widget(self.progress)

        self.character = TappableImage(source="shelly.png",
                                       size_hint=(0.6,0.45),
                                       pos_hint={"center_x":0.5, "center_y":0.45})
        self.character.bind(on_touch_down=self.on_touch)
        self.add_widget(self.character)

        self.shop_btn = Button(text="SHOP",
                               size_hint=(0.5,0.08),
                               pos_hint={"center_x":0.5, "y":0.05},
                               background_normal="",
                               background_color=(1,0.6,0.1,0.95))
        self.shop_btn.bind(on_press=self.open_shop)
        self.add_widget(self.shop_btn)

        self.click_sound = SoundLoader.load("click.wav")
        self.last_click_times = []

        self.load_game()
        self.update_ui_after_load()

    def save_game(self):
        data = {"taps": self.taps, "coins": self.coins, "level": self.level}
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f)

    def load_game(self):
        if os.path.exists(SAVE_FILE):
            with open(SAVE_FILE, "r") as f:
                d = json.load(f)
                self.taps = d.get("taps",0)
                self.coins = d.get("coins",0)
                self.level = d.get("level",0)

    def update_ui_after_load(self):
        if self.level == 0:
            self.character.source = "shelly.png"
            self.progress.max = LEVEL_THRESHOLDS[0]
        elif self.level == 1:
            self.character.source = "nita.png"
            self.progress.max = LEVEL_THRESHOLDS[1]
        else:
            self.character.source = "colt.png"
            self.progress.max = LEVEL_THRESHOLDS[1]
            self.progress.value = LEVEL_THRESHOLDS[1]

        self.progress.value = min(self.taps, self.progress.max)
        self.update_labels()

    def spawn_sparks(self, x, y):
        now = time.time()
        self.last_click_times = [t for t in self.last_click_times if now - t < 0.5]
        self.last_click_times.append(now)

        high_rate = len(self.last_click_times) > 8
        color = (1,0.5,0.1) if high_rate else (1,1,0.3)
        count = 2 if high_rate else 5

        for _ in range(count):
            s = Spark(x, y, color=color)
            self.add_widget(s)

    # ---------- TOUCH HANDLER ----------
    def on_touch(self, instance, touch):
        if self.character.collide_point(*touch.pos):
            if self.click_sound:
                self.click_sound.play()
            self.spawn_sparks(*touch.pos)
            self.process_tap()
            return True
        return False

    def process_tap(self):
        self.taps += 1
        if self.taps % 3 == 0:
            self.coins += 1
        if self.oligarch_active:
            self.coins += 1

        self.check_level_up()
        self.animate_progress()
        self.update_labels()
        self.save_game()

    def check_level_up(self):
        if self.level == 0 and self.taps >= LEVEL_THRESHOLDS[0]:
            self.level = 1
            self.character.source = "nita.png"
            self.progress.max = LEVEL_THRESHOLDS[1]
        elif self.level == 1 and self.taps >= LEVEL_THRESHOLDS[1]:
            self.level = 2
            self.character.source = "colt.png"
            self.progress.max = LEVEL_THRESHOLDS[1]
            self.progress.value = LEVEL_THRESHOLDS[1]

    def animate_progress(self):
        if self.level < 2:
            Animation(value=min(self.taps,self.progress.max), d=0.12, t="out_quad").start(self.progress)

    def update_labels(self):
        self.level_label.text = f"Lv {self.level}"
        self.tap_label.text = f"{self.taps} taps"
        self.coin_label.text = f"{self.coins} coins"

    def open_shop(self, *_):
        ShopPopup(self).open()

    def buy_auto_clicker(self, price, power):
        if self.coins >= price:
            self.coins -= price
            Clock.schedule_interval(lambda dt: self.auto_click(power), 0.5)
            Clock.schedule_once(lambda dt: self.stop_auto(), 300)
            self.update_labels()
            self.save_game()

    def auto_click(self, power):
        for _ in range(power):
            self.process_tap()

    def stop_auto(self):
        Clock.unschedule(self.auto_click)

    def buy_oligarch(self, price):
        if self.coins >= price:
            self.coins -= price
            self.oligarch_active = True
            Clock.schedule_once(self.stop_oligarch, 30)
            self.update_labels()
            self.save_game()

    def stop_oligarch(self, *_):
        self.oligarch_active = False


class TapGameApp(App):
    def build(self):
        return TapGame()


if __name__ == "__main__":
    TapGameApp().run()
