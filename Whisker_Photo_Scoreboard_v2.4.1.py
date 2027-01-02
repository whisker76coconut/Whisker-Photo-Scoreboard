# -*- coding: utf-8 -*-
"""
界面使用 Python 标准库；图片读取、裁切和缩放使用 Pillow。
运行源码前可执行：python -m pip install Pillow
"""
from dataclasses import dataclass
import sys
import time
import math
import webbrowser
import subprocess
import os
import threading
import traceback
import json
import re
import string
import tempfile
import unicodedata
import uuid
from itertools import permutations
from pathlib import Path
import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk, colorchooser, filedialog
from typing import Optional
from PIL import Image, ImageOps, ImageTk
from tkinter import font as tkfont


# 可在此修改启动时的默认队伍名称和比分。
LEFT_NAME = "London"
RIGHT_NAME = "Manchester"
LEFT_SCORE = 0
RIGHT_SCORE = 0
MATCH_TITLE = "Inter-School Competition"

# 可自由选择任意 RGB 颜色，队伍文字会自动调整为黑色或白色。
LEFT_COLOR = "#17456B"
RIGHT_COLOR = "#8B302F"


def contrasting_text_color(color):
    """按 sRGB 相对亮度比较黑色与白色文字的对比度，选择较高者。"""
    rgb = [int(color[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in rgb
    ]
    luminance = sum(channel * weight for channel, weight in
                    zip(linear, (0.2126, 0.7152, 0.0722)))
    black_contrast = (luminance + 0.05) / 0.05
    white_contrast = 1.05 / (luminance + 0.05)
    return "#000000" if black_contrast >= white_contrast else "#FFFFFF"



MIN_PANEL_IMAGE_SIZE = (1920, 1600)
PANEL_IMAGE_ASPECT_RATIO = (6, 5)


class ImageRequirementsError(ValueError):
    """图片宽高不足或长宽比不符合 6:5。"""
    def __init__(self, size):
        self.size = size
        super().__init__(f"{size[0]}x{size[1]}")


def load_panel_image(path):
    """检查实际显示方向的图片尺寸及 6:5 比例，保留原图供各屏独立中心裁切。"""
    with Image.open(path) as original:
        source = ImageOps.exif_transpose(original)
        width, height = source.size
        min_w, min_h = MIN_PANEL_IMAGE_SIZE
        ratio_w, ratio_h = PANEL_IMAGE_ASPECT_RATIO
        # 使用整数交叉相乘，精确检验 6:5，避免浮点误差。
        if (width < min_w or height < min_h or
                width * ratio_h != height * ratio_w):
            raise ImageRequirementsError(source.size)
        # 保留完整像素资料，窗口变化时不会重复裁切、损失画面。
        mode = "RGBA" if "A" in source.getbands() or "transparency" in source.info else "RGB"
        return source.convert(mode)


def fit_panel_image(image, width, height, background):
    """等比缩放及居中裁切，精确覆盖整个面板；不拉伸、不留边。"""
    fitted = ImageOps.fit(image, (width, height), Image.Resampling.LANCZOS,
                          centering=(0.5, 0.5))
    # 透明 PNG 的透明区域以原来设定的面板颜色填充。
    if fitted.mode == "RGBA":
        result = Image.new("RGBA", (width, height), background)
        result.alpha_composite(fitted)
        return result.convert("RGB")
    return fitted.convert("RGB")


LANGUAGE_GROUPS = (('Asia',
  '亞洲',
  '亚洲',
  (('East Asia', '東亞', '东亚', ('zh-TW', 'zh-CN', 'yue', 'mn', 'ja', 'ko')),
   ('Southeast Asia', '東南亞', '东南亚', ('ms', 'id', 'fil', 'vi', 'th', 'my', 'lo', 'km', 'jv', 'su')),
   ('South Asia',
    '南亞',
    '南亚',
    ('bn',
     'ne',
     'hi',
     'bho',
     'or',
     'mr',
     'gu',
     'pa-Guru',
     'pa-Arab',
     'ur',
     'te',
     'kn',
     'ml',
     'ta',
     'si')),
   ('Central Asia', '中亞', '中亚', ('kk', 'ky', 'uz', 'tg', 'tk')),
   ('West Asia and Afghanistan',
    '西亞及阿富汗',
    '西亚及阿富汗',
    ('ps', 'prs', 'fa', 'az', 'hy', 'ka', 'ku', 'ckb', 'tr', 'ar', 'he')))),
 ('Europe',
  '歐洲',
  '欧洲',
  (('Eastern Europe', '東歐', '东欧', ('ru', 'uk', 'pl', 'cs', 'sk', 'hu', 'ro', 'bg')),
   ('Northern Europe and Baltic States',
    '北歐及波羅的海地區',
    '北欧及波罗的海地区',
    ('lt', 'lv', 'et', 'fi', 'sv', 'nb', 'da', 'is')),
   ('Western Europe', '西歐', '西欧', ('en', 'de', 'fr', 'nl', 'ga', 'cy', 'gd', 'br', 'kw', 'gv')),
   ('Southern Europe', '南歐', '南欧', ('sl', 'hr', 'sr', 'mk', 'sq', 'el', 'it', 'ca', 'es', 'pt')))),
 ('Africa',
  '非洲',
  '非洲',
  (('East Africa', '東非', '东非', ('so', 'am', 'om', 'sw', 'rw', 'mg')),
   ('Central Africa', '中非', '中非', ('ln',)),
   ('West Africa', '西非', '西非', ('ha', 'ff', 'yo', 'ig')),
   ('Southern Africa', '南部非洲', '南部非洲', ('sn', 'zu', 'af')))),
 ('South America', '南美洲', '南美洲', (('', '', '', ('pt-BR', 'qu', 'ay', 'gn')),)),
 ('North America', '北美洲', '北美洲', (('', '', '', ('yua', 'ht')),)),
 ('Oceania',
  '大洋洲',
  '大洋洲',
  (('Melanesia', '美拉尼西亞', '美拉尼西亚', ('tpi', 'pis', 'bi', 'fj')),
   ('Micronesia', '密克羅尼西亞', '密克罗尼西亚', ('gil',)),
   ('Polynesia', '波利尼西亞', '波利尼西亚', ('mi', 'to', 'sm', 'ty', 'haw')))),
 ('International Auxiliary Language', '國際輔助語言', '国际辅助语言', (('', '', '', ('eo',)),)))

LANGUAGE_NAMES = {'zh-TW': '正體中文',
 'zh-CN': '简体中文',
 'yue': '廣東話',
 'mn': 'Монгол хэл',
 'ja': '日本語',
 'ko': '한국어',
 'ms': 'Bahasa Melayu',
 'id': 'Bahasa Indonesia',
 'fil': 'Filipino',
 'vi': 'Tiếng Việt',
 'th': 'ไทย',
 'my': 'မြန်မာ',
 'lo': 'ລາວ',
 'km': 'ខ្មែរ',
 'jv': 'Basa Jawa',
 'su': 'Basa Sunda',
 'bn': 'বাংলা',
 'ne': 'नेपाली',
 'hi': 'हिन्दी',
 'bho': 'भोजपुरी',
 'or': 'ଓଡ଼ିଆ',
 'mr': 'मराठी',
 'gu': 'ગુજરાતી',
 'pa-Guru': 'ਪੰਜਾਬੀ (ਗੁਰਮੁਖੀ)',
 'pa-Arab': 'پنجابی (شاہ مکھی)',
 'ur': 'اردو',
 'te': 'తెలుగు',
 'kn': 'ಕನ್ನಡ',
 'ml': 'മലയാളം',
 'ta': 'தமிழ்',
 'si': 'සිංහල',
 'kk': 'Қазақ тілі',
 'ky': 'Кыргызча',
 'uz': 'Oʻzbek tili',
 'tg': 'Тоҷикӣ',
 'tk': 'Türkmen dili',
 'ps': 'پښتو',
 'prs': 'دری',
 'fa': 'فارسی',
 'az': 'Azərbaycanca',
 'hy': 'Հայերեն',
 'ka': 'ქართული',
 'ku': 'Kurdî (Kurmancî)',
 'ckb': 'کوردی (سۆرانی)',
 'tr': 'Türkçe',
 'ar': 'العربية',
 'he': 'עברית',
 'ru': 'Русский',
 'uk': 'Українська',
 'pl': 'Polski',
 'cs': 'Čeština',
 'sk': 'Slovenčina',
 'hu': 'Magyar',
 'ro': 'Română',
 'bg': 'Български',
 'lt': 'Lietuvių',
 'lv': 'Latviešu',
 'et': 'Eesti',
 'fi': 'Suomi',
 'sv': 'Svenska',
 'nb': 'Norsk bokmål',
 'da': 'Dansk',
 'is': 'Íslenska',
 'en': 'English',
 'de': 'Deutsch',
 'fr': 'Français',
 'nl': 'Nederlands',
 'ga': 'Gaeilge',
 'cy': 'Cymraeg',
 'gd': 'Gàidhlig',
 'br': 'Brezhoneg',
 'kw': 'Kernewek',
 'gv': 'Gaelg',
 'sl': 'Slovenščina',
 'hr': 'Hrvatski',
 'sr': 'Српски',
 'mk': 'Македонски',
 'sq': 'Shqip',
 'el': 'Ελληνικά',
 'it': 'Italiano',
 'ca': 'Català',
 'es': 'Español',
 'pt': 'Português',
 'so': 'Soomaali',
 'am': 'አማርኛ',
 'om': 'Afaan Oromoo',
 'sw': 'Kiswahili',
 'rw': 'Ikinyarwanda',
 'mg': 'Malagasy',
 'ln': 'Lingála',
 'ha': 'Hausa',
 'ff': 'Fulfulde',
 'yo': 'Yorùbá',
 'ig': 'Igbo',
 'sn': 'ChiShona',
 'zu': 'isiZulu',
 'af': 'Afrikaans',
 'pt-BR': 'Português (Brasil)',
 'qu': 'Runasimi (Qullaw)',
 'ay': 'Aymar aru',
 'gn': "Avañe'ẽ",
 'yua': 'Maaya tʼaan',
 'ht': 'Kreyòl ayisyen',
 'tpi': 'Tok Pisin',
 'pis': 'Solomon Pijin',
 'bi': 'Bislama',
 'fj': 'Vosa Vakaviti',
 'gil': 'Te taetae ni Kiribati',
 'mi': 'Te reo Māori',
 'to': 'Lea faka-Tonga',
 'sm': 'Gagana Samoa',
 'ty': 'Reo Tahiti',
 'haw': 'ʻŌlelo Hawaiʻi',
 'eo': 'Esperanto'}

TRANSLATIONS = {'en': {'control': 'Referee Control',
        'audience': 'Audience Display',
        'left_plus': 'Left +1',
        'left_minus': 'Left -1',
        'swap': 'Swap',
        'reset': 'Reset Score',
        'edit_names': 'Edit Teams',
        'fullscreen': 'Fullscreen',
        'right_minus': 'Right -1',
        'right_plus': 'Right +1',
        'start': 'Start Timer',
        'pause': 'Pause Timer',
        'reset_clock': 'Reset Timer',
        'record': 'Record Game',
        'settings': 'Match Settings',
        'instructions': 'Instructions',
        'language': 'Language',
        'about': 'About',
        'left_name': 'Left team name',
        'right_name': 'Right team name',
        'match_title': 'Match title',
        'current_game': 'Current game',
        'wins': 'Games won',
        'game': 'Game {game}',
        'ok': 'OK',
        'cancel': 'Cancel',
        'yes': 'Yes',
        'no': 'No',
        'tied': 'The scores are tied. No winner can be recorded.',
        'confirm': 'Record {winner} as the winner of game {game}?\nScores: {score}\nThe winner gains one game, scores reset and the next game begins.',
        'invalid': 'Enter a title, a positive game number and non-negative win counts.',
        'display_settings': 'Display Settings',
        'display_error': 'Check Windows display settings.',
        'direction': 'Left/right refer to the referee control screen.',
        'single': 'Single-screen mode',
        'help': 'Connect a laptop to an external monitor or TV and select Extend in Windows display settings.\nThe referee and audience see reversed scores synchronized in real time.',
        'shortcuts': 'Keyboard shortcuts',
        'developer': 'Developed by Whisker',
        'email': 'Email',
        'free': 'This software is provided free of charge.',
        'rights': 'All rights reserved.',
        'default_left': 'London',
        'default_right': 'Manchester',
        'default_title': 'Inter-School Competition'},
 'zh-TW': {'control': '裁判操作端',
           'audience': '觀眾顯示端',
           'left_plus': '左+1',
           'left_minus': '左-1',
           'swap': '交換',
           'reset': '歸零',
           'edit_names': '修改隊名',
           'fullscreen': '全螢幕',
           'right_minus': '右-1',
           'right_plus': '右+1',
           'start': '開始計時',
           'pause': '暫停計時',
           'reset_clock': '時間歸零',
           'record': '記錄本局',
           'settings': '比賽設定',
           'instructions': '使用說明',
           'language': '語言',
           'about': '關於',
           'left_name': '左隊名稱',
           'right_name': '右隊名稱',
           'match_title': '比賽名稱',
           'current_game': '目前局數',
           'wins': '勝局',
           'game': '第 {game} 局',
           'ok': '確定',
           'cancel': '取消',
           'yes': '是',
           'no': '否',
           'tied': '目前比分相同，無法確定本局勝方。',
           'confirm': '確認第{game}局由{winner}獲勝？\n比分 {score}\n確認後增加勝方勝局數、比分歸零並進入下一局。',
           'invalid': '請輸入比賽名稱、正整數局數及非負整數勝局數。',
           'display_settings': '顯示設定',
           'display_error': '請檢查 Windows 顯示設定。',
           'direction': '左右以裁判操作端為準。',
           'single': '單螢幕模式',
           'help': '請使用筆記型電腦，外接螢幕或電視機，並在 Windows 中選擇延伸顯示。\n裁判端和觀眾端比分將反向排列，並即時同步。',
           'shortcuts': '鍵盤快速鍵',
           'developer': '由 Whisker 開發',
           'email': '電子郵件',
           'free': '本軟體完全免費。',
           'rights': '保留所有權利。',
           'default_left': '臺北',
           'default_right': '高雄',
           'default_title': '校際比賽'},
 'zh-CN': {'control': '裁判操作端',
           'audience': '观众显示端',
           'left_plus': '左+1',
           'left_minus': '左-1',
           'swap': '交换',
           'reset': '归零',
           'edit_names': '修改队名',
           'fullscreen': '全屏',
           'right_minus': '右-1',
           'right_plus': '右+1',
           'start': '计时开始',
           'pause': '计时暂停',
           'reset_clock': '时间归零',
           'record': '记录本局',
           'settings': '比赛设定',
           'instructions': '使用说明',
           'language': '语言',
           'about': '关于',
           'left_name': '左队名称',
           'right_name': '右队名称',
           'match_title': '比赛名称',
           'current_game': '当前局数',
           'wins': '赢局',
           'game': '第 {game} 局',
           'ok': '确定',
           'cancel': '取消',
           'yes': '是',
           'no': '否',
           'tied': '目前比分相同，不能确定本局胜方。',
           'confirm': '确认第{game}局由{winner}获胜？\n比分 {score}\n确认后增加胜方胜局数、比分归零并进入下一局。',
           'invalid': '请输入比赛名称、正整数局数及非负整数赢局数。',
           'display_settings': '显示设置',
           'display_error': '请检查 Windows 显示设置。',
           'direction': '左右以裁判操作端为准。',
           'single': '单荧幕模式',
           'help': '请使用笔记本电脑，外接显示器或电视机，并在 Windows 中选择扩展显示。\n裁判端和观众端比分将反向排列，并即时同步。',
           'shortcuts': '键盘快捷键',
           'developer': '由 Whisker 开发',
           'email': '电子邮箱',
           'free': '本软件完全免费。',
           'rights': '保留所有权利。',
           'default_left': '北京',
           'default_right': '上海',
           'default_title': '校际比赛'},
 'ms': {'control': 'Kawalan Pengadil',
        'audience': 'Paparan Penonton',
        'left_plus': 'Kiri +1',
        'left_minus': 'Kiri -1',
        'swap': 'Tukar',
        'reset': 'Set Semula Skor',
        'edit_names': 'Edit Pasukan',
        'fullscreen': 'Skrin Penuh',
        'right_minus': 'Kanan -1',
        'right_plus': 'Kanan +1',
        'start': 'Mula Masa',
        'pause': 'Jeda Masa',
        'reset_clock': 'Set Semula Masa',
        'record': 'Rekod Set',
        'settings': 'Tetapan Perlawanan',
        'instructions': 'Panduan',
        'language': 'Bahasa',
        'about': 'Perihal',
        'left_name': 'Nama pasukan kiri',
        'right_name': 'Nama pasukan kanan',
        'match_title': 'Nama perlawanan',
        'current_game': 'Set semasa',
        'wins': 'Set dimenangi',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Batal',
        'yes': 'Ya',
        'no': 'Tidak',
        'tied': 'Skor seri. Pemenang belum dapat ditentukan.',
        'confirm': 'Sahkan {winner} menang set {game}?\nSkor: {score}\nTambah satu kemenangan, kosongkan skor dan mulakan set berikutnya.',
        'invalid': 'Masukkan nama, nombor set positif dan bilangan kemenangan bukan negatif.',
        'display_settings': 'Tetapan Paparan',
        'display_error': 'Semak tetapan paparan Windows.',
        'direction': 'Kiri/kanan berdasarkan skrin kawalan pengadil.',
        'single': 'Mod satu skrin',
        'help': 'Sambungkan komputer riba ke monitor atau TV dan pilih Extend dalam tetapan paparan Windows.\nSkor pengadil dan penonton dipaparkan terbalik dan disegerakkan serta-merta.',
        'shortcuts': 'Pintasan papan kekunci',
        'developer': 'Dibangunkan oleh Whisker',
        'email': 'E-mel',
        'free': 'Perisian ini disediakan secara percuma.',
        'rights': 'Hak cipta terpelihara.',
        'default_left': 'Kuala Lumpur',
        'default_right': 'Ipoh',
        'default_title': 'Pertandingan Antara Sekolah'},
 'id': {'control': 'Kontrol Wasit',
        'audience': 'Layar Penonton',
        'left_plus': 'Kiri +1',
        'left_minus': 'Kiri -1',
        'swap': 'Tukar',
        'reset': 'Atur Ulang Skor',
        'edit_names': 'Edit Tim',
        'fullscreen': 'Layar Penuh',
        'right_minus': 'Kanan -1',
        'right_plus': 'Kanan +1',
        'start': 'Mulai Timer',
        'pause': 'Jeda Timer',
        'reset_clock': 'Atur Ulang Timer',
        'record': 'Catat Gim',
        'settings': 'Pengaturan Pertandingan',
        'instructions': 'Petunjuk',
        'language': 'Bahasa',
        'about': 'Tentang',
        'left_name': 'Nama tim kiri',
        'right_name': 'Nama tim kanan',
        'match_title': 'Nama pertandingan',
        'current_game': 'Gim saat ini',
        'wins': 'Gim dimenangkan',
        'game': 'Gim {game}',
        'ok': 'OK',
        'cancel': 'Batal',
        'yes': 'Ya',
        'no': 'Tidak',
        'tied': 'Skor seri. Pemenang belum dapat ditentukan.',
        'confirm': 'Tetapkan {winner} sebagai pemenang gim {game}?\nSkor: {score}\nTambah kemenangan, reset skor, dan mulai gim berikutnya.',
        'invalid': 'Masukkan nama, nomor gim positif, dan jumlah kemenangan tidak negatif.',
        'display_settings': 'Pengaturan Tampilan',
        'display_error': 'Periksa pengaturan tampilan Windows.',
        'direction': 'Kiri/kanan berdasarkan layar kontrol wasit.',
        'single': 'Mode satu layar',
        'help': 'Hubungkan laptop ke monitor atau TV dan pilih Extend pada Windows.\nSkor kedua layar ditampilkan terbalik dan tersinkronisasi secara langsung.',
        'shortcuts': 'Pintasan keyboard',
        'developer': 'Dikembangkan oleh Whisker',
        'email': 'Email',
        'free': 'Perangkat lunak ini disediakan secara gratis.',
        'rights': 'Seluruh hak cipta dilindungi.',
        'default_left': 'Jakarta',
        'default_right': 'Surabaya',
        'default_title': 'Kompetisi Antarsekolah'},
 'fr': {'control': 'Contrôle arbitre',
        'audience': 'Écran public',
        'left_plus': 'Gauche +1',
        'left_minus': 'Gauche -1',
        'swap': 'Inverser',
        'reset': 'Réinitialiser',
        'edit_names': 'Modifier équipes',
        'fullscreen': 'Plein écran',
        'right_minus': 'Droite -1',
        'right_plus': 'Droite +1',
        'start': 'Démarrer chrono',
        'pause': 'Pause chrono',
        'reset_clock': 'Réinit. chrono',
        'record': 'Valider manche',
        'settings': 'Paramètres du match',
        'instructions': 'Mode d’emploi',
        'language': 'Langue',
        'about': 'À propos',
        'left_name': 'Nom équipe gauche',
        'right_name': 'Nom équipe droite',
        'match_title': 'Nom du match',
        'current_game': 'Manche actuelle',
        'wins': 'Manches gagnées',
        'game': 'Manche {game}',
        'ok': 'OK',
        'cancel': 'Annuler',
        'yes': 'Oui',
        'no': 'Non',
        'tied': 'Égalité : aucun vainqueur ne peut être enregistré.',
        'confirm': 'Valider {winner} comme vainqueur de la manche {game} ?\nScore : {score}\nLa victoire est ajoutée, le score remis à zéro et la manche suivante débute.',
        'invalid': 'Saisissez un titre, un numéro de manche positif et des victoires non négatives.',
        'display_settings': 'Paramètres d’affichage',
        'display_error': 'Vérifiez les paramètres d’affichage Windows.',
        'direction': 'Gauche/droite selon l’écran de contrôle de l’arbitre.',
        'single': 'Mode écran unique',
        'help': 'Reliez un ordinateur portable à un écran ou téléviseur et choisissez Étendre dans Windows.\nLes scores sont inversés entre les deux écrans et synchronisés en temps réel.',
        'shortcuts': 'Raccourcis clavier',
        'developer': 'Développé par Whisker',
        'email': 'E-mail',
        'free': 'Ce logiciel est fourni gratuitement.',
        'rights': 'Tous droits réservés.',
        'default_left': 'Paris',
        'default_right': 'Marseille',
        'default_title': 'Compétition interscolaire'},
 'es': {'control': 'Control del árbitro',
        'audience': 'Pantalla del público',
        'left_plus': 'Izq. +1',
        'left_minus': 'Izq. -1',
        'swap': 'Intercambiar',
        'reset': 'Reiniciar marcador',
        'edit_names': 'Editar equipos',
        'fullscreen': 'Pantalla completa',
        'right_minus': 'Der. -1',
        'right_plus': 'Der. +1',
        'start': 'Iniciar reloj',
        'pause': 'Pausar reloj',
        'reset_clock': 'Reiniciar reloj',
        'record': 'Registrar juego',
        'settings': 'Ajustes del partido',
        'instructions': 'Instrucciones',
        'language': 'Idioma',
        'about': 'Acerca de',
        'left_name': 'Nombre equipo izquierdo',
        'right_name': 'Nombre equipo derecho',
        'match_title': 'Título del partido',
        'current_game': 'Juego actual',
        'wins': 'Juegos ganados',
        'game': 'Juego {game}',
        'ok': 'Aceptar',
        'cancel': 'Cancelar',
        'yes': 'Sí',
        'no': 'No',
        'tied': 'El marcador está empatado. No hay ganador.',
        'confirm': '¿Registrar a {winner} como ganador del juego {game}?\nMarcador: {score}\nSe suma una victoria, se reinicia el marcador y comienza el siguiente juego.',
        'invalid': 'Introduzca un título, un número de juego positivo y victorias no negativas.',
        'display_settings': 'Ajustes de pantalla',
        'display_error': 'Revise los ajustes de pantalla de Windows.',
        'direction': 'Izquierda/derecha según la pantalla de control del árbitro.',
        'single': 'Modo de una pantalla',
        'help': 'Conecte un portátil a un monitor o televisor y seleccione Extender en Windows.\nLos marcadores se muestran invertidos y se sincronizan en tiempo real.',
        'shortcuts': 'Atajos de teclado',
        'developer': 'Desarrollado por Whisker',
        'email': 'Correo electrónico',
        'free': 'Este software se proporciona gratuitamente.',
        'rights': 'Todos los derechos reservados.',
        'default_left': 'Madrid',
        'default_right': 'Barcelona',
        'default_title': 'Competición interescolar'},
 'pt': {'control': 'Controle do árbitro',
        'audience': 'Tela do público',
        'left_plus': 'Esq. +1',
        'left_minus': 'Esq. -1',
        'swap': 'Trocar',
        'reset': 'Zerar placar',
        'edit_names': 'Editar equipes',
        'fullscreen': 'Tela cheia',
        'right_minus': 'Dir. -1',
        'right_plus': 'Dir. +1',
        'start': 'Iniciar cronômetro',
        'pause': 'Pausar cronômetro',
        'reset_clock': 'Zerar cronômetro',
        'record': 'Registrar jogo',
        'settings': 'Configurar partida',
        'instructions': 'Instruções',
        'language': 'Idioma',
        'about': 'Sobre',
        'left_name': 'Nome da equipe esquerda',
        'right_name': 'Nome da equipe direita',
        'match_title': 'Título da partida',
        'current_game': 'Jogo atual',
        'wins': 'Jogos vencidos',
        'game': 'Jogo {game}',
        'ok': 'OK',
        'cancel': 'Cancelar',
        'yes': 'Sim',
        'no': 'Não',
        'tied': 'Placar empatado. Não há vencedor.',
        'confirm': 'Registrar {winner} como vencedor do jogo {game}?\nPlacar: {score}\nSoma uma vitória, zera o placar e inicia o próximo jogo.',
        'invalid': 'Informe um título, número de jogo positivo e vitórias não negativas.',
        'display_settings': 'Configurações de tela',
        'display_error': 'Verifique as configurações de tela do Windows.',
        'direction': 'Esquerda/direita conforme a tela de controle do árbitro.',
        'single': 'Modo de tela única',
        'help': 'Conecte um notebook a um monitor ou TV e selecione Estender no Windows.\nOs placares aparecem invertidos e são sincronizados em tempo real.',
        'shortcuts': 'Atalhos de teclado',
        'developer': 'Desenvolvido por Whisker',
        'email': 'E-mail',
        'free': 'Este software é fornecido gratuitamente.',
        'rights': 'Todos os direitos reservados.',
        'default_left': 'Lisboa',
        'default_right': 'Porto',
        'default_title': 'Competição interescolar'},
 'fil': {'control': 'Kontrol ng Referee',
         'audience': 'Display ng Manonood',
         'left_plus': 'Kaliwa +1',
         'left_minus': 'Kaliwa -1',
         'swap': 'Pagpalitin',
         'reset': 'I-reset ang Iskor',
         'edit_names': 'Baguhin ang Koponan',
         'fullscreen': 'Buong Screen',
         'right_minus': 'Kanan -1',
         'right_plus': 'Kanan +1',
         'start': 'Simulan ang Oras',
         'pause': 'I-pause ang Oras',
         'reset_clock': 'I-reset ang Oras',
         'record': 'Itala ang Laro',
         'settings': 'Mga Setting ng Laban',
         'instructions': 'Mga Tagubilin',
         'language': 'Wika',
         'about': 'Tungkol',
         'left_name': 'Pangalan ng kaliwang koponan',
         'right_name': 'Pangalan ng kanang koponan',
         'match_title': 'Pamagat ng laban',
         'current_game': 'Kasalukuyang laro',
         'wins': 'Mga panalo',
         'game': 'Laro {game}',
         'ok': 'OK',
         'cancel': 'Kanselahin',
         'yes': 'Oo',
         'no': 'Hindi',
         'tied': 'Tabla ang iskor. Wala pang panalo.',
         'confirm': 'Itala si {winner} bilang nanalo sa laro {game}?\nIskor: {score}\nMagdagdag ng panalo, i-reset ang iskor at simulan ang susunod na laro.',
         'invalid': 'Maglagay ng pamagat, positibong numero ng laro at di-negatibong bilang ng panalo.',
         'display_settings': 'Mga Setting ng Display',
         'display_error': 'Suriin ang display settings ng Windows.',
         'direction': 'Kaliwa/kanan ayon sa control screen ng referee.',
         'single': 'Isang screen',
         'help': 'Ikonekta ang laptop sa monitor o TV at piliin ang Extend sa Windows.\nMagkabaligtad ang mga iskor sa dalawang screen at sabay na naa-update.',
         'shortcuts': 'Mga shortcut sa keyboard',
         'developer': 'Binuo ni Whisker',
         'email': 'Email',
         'free': 'Ang software na ito ay libre.',
         'rights': 'Nakalaan ang lahat ng karapatan.',
         'default_left': 'Maynila',
         'default_right': 'Lungsod ng Cebu',
         'default_title': 'Paligsahan ng mga Paaralan'},
 'vi': {'control': 'Điều khiển trọng tài',
        'audience': 'Màn hình khán giả',
        'left_plus': 'Trái +1',
        'left_minus': 'Trái -1',
        'swap': 'Đổi bên',
        'reset': 'Đặt lại điểm',
        'edit_names': 'Sửa tên đội',
        'fullscreen': 'Toàn màn hình',
        'right_minus': 'Phải -1',
        'right_plus': 'Phải +1',
        'start': 'Bắt đầu giờ',
        'pause': 'Tạm dừng giờ',
        'reset_clock': 'Đặt lại giờ',
        'record': 'Ghi nhận ván',
        'settings': 'Cài đặt trận đấu',
        'instructions': 'Hướng dẫn',
        'language': 'Ngôn ngữ',
        'about': 'Giới thiệu',
        'left_name': 'Tên đội bên trái',
        'right_name': 'Tên đội bên phải',
        'match_title': 'Tên trận đấu',
        'current_game': 'Ván hiện tại',
        'wins': 'Ván thắng',
        'game': 'Ván {game}',
        'ok': 'OK',
        'cancel': 'Hủy',
        'yes': 'Có',
        'no': 'Không',
        'tied': 'Điểm hòa. Chưa thể xác định đội thắng.',
        'confirm': 'Xác nhận {winner} thắng ván {game}?\nĐiểm: {score}\nTăng số ván thắng, đặt lại điểm và sang ván tiếp theo.',
        'invalid': 'Nhập tên, số ván nguyên dương và số ván thắng không âm.',
        'display_settings': 'Cài đặt hiển thị',
        'display_error': 'Kiểm tra cài đặt hiển thị Windows.',
        'direction': 'Trái/phải theo màn hình điều khiển trọng tài.',
        'single': 'Chế độ một màn hình',
        'help': 'Kết nối máy tính xách tay với màn hình hoặc TV rồi chọn mở rộng màn hình trong Windows.\nĐiểm hai màn hình đảo bên và đồng bộ tức thì.',
        'shortcuts': 'Phím tắt',
        'developer': 'Phát triển bởi Whisker',
        'email': 'Email',
        'free': 'Phần mềm này được cung cấp miễn phí.',
        'rights': 'Bảo lưu mọi quyền.',
        'default_left': 'Hà Nội',
        'default_right': 'Thành phố Hồ Chí Minh',
        'default_title': 'Giải đấu liên trường'},
 'th': {'control': 'หน้าควบคุมกรรมการ',
        'audience': 'หน้าจอผู้ชม',
        'left_plus': 'ซ้าย +1',
        'left_minus': 'ซ้าย -1',
        'swap': 'สลับ',
        'reset': 'ล้างคะแนน',
        'edit_names': 'แก้ชื่อทีม',
        'fullscreen': 'เต็มจอ',
        'right_minus': 'ขวา -1',
        'right_plus': 'ขวา +1',
        'start': 'เริ่มจับเวลา',
        'pause': 'พักเวลา',
        'reset_clock': 'ล้างเวลา',
        'record': 'บันทึกเกม',
        'settings': 'ตั้งค่าการแข่งขัน',
        'instructions': 'วิธีใช้',
        'language': 'ภาษา',
        'about': 'เกี่ยวกับ',
        'left_name': 'ชื่อทีมซ้าย',
        'right_name': 'ชื่อทีมขวา',
        'match_title': 'ชื่อการแข่งขัน',
        'current_game': 'เกมปัจจุบัน',
        'wins': 'เกมที่ชนะ',
        'game': 'เกมที่ {game}',
        'ok': 'ตกลง',
        'cancel': 'ยกเลิก',
        'yes': 'ใช่',
        'no': 'ไม่',
        'tied': 'คะแนนเสมอกัน ยังระบุผู้ชนะไม่ได้',
        'confirm': 'ยืนยันให้ {winner} ชนะเกมที่ {game} หรือไม่?\nคะแนน: {score}\nเพิ่มชัยชนะ ล้างคะแนน และเริ่มเกมถัดไป',
        'invalid': 'กรอกชื่อ เกมเป็นจำนวนเต็มบวก และจำนวนเกมที่ชนะไม่ติดลบ',
        'display_settings': 'ตั้งค่าจอภาพ',
        'display_error': 'ตรวจสอบการตั้งค่าจอภาพ Windows',
        'direction': 'ซ้ายและขวาอ้างอิงจากหน้าควบคุมกรรมการ',
        'single': 'โหมดจอเดียว',
        'help': 'เชื่อมต่อแล็ปท็อปกับจอภาพหรือทีวีแล้วเลือกขยายจอใน Windows\nคะแนนสองจอจะสลับด้านและซิงค์ทันที',
        'shortcuts': 'แป้นลัด',
        'developer': 'พัฒนาโดย Whisker',
        'email': 'อีเมล',
        'free': 'ซอฟต์แวร์นี้ให้ใช้ฟรี',
        'rights': 'สงวนลิขสิทธิ์',
        'default_left': 'กรุงเทพฯ',
        'default_right': 'เชียงใหม่',
        'default_title': 'การแข่งขันระหว่างโรงเรียน'},
 'my': {'control': 'ဒိုင်လူကြီး ထိန်းချုပ်မှု',
        'audience': 'ပရိသတ် မျက်နှာပြင်',
        'left_plus': 'ဘယ် +1',
        'left_minus': 'ဘယ် -1',
        'swap': 'လဲလှယ်',
        'reset': 'ရမှတ် ပြန်စ',
        'edit_names': 'အသင်းအမည် ပြင်ရန်',
        'fullscreen': 'မျက်နှာပြင်အပြည့်',
        'right_minus': 'ညာ -1',
        'right_plus': 'ညာ +1',
        'start': 'အချိန် စတင်',
        'pause': 'အချိန် ခေတ္တရပ်',
        'reset_clock': 'အချိန် ပြန်စ',
        'record': 'ပွဲ မှတ်တမ်းတင်',
        'settings': 'ပွဲ ဆက်တင်',
        'instructions': 'အသုံးပြုနည်း',
        'language': 'ဘာသာစကား',
        'about': 'အကြောင်း',
        'left_name': 'ဘယ်အသင်း အမည်',
        'right_name': 'ညာအသင်း အမည်',
        'match_title': 'ပြိုင်ပွဲ အမည်',
        'current_game': 'လက်ရှိပွဲ',
        'wins': 'အနိုင်ရပွဲ',
        'game': 'ပွဲ {game}',
        'ok': 'အတည်ပြု',
        'cancel': 'ပယ်ဖျက်',
        'yes': 'ဟုတ်ကဲ့',
        'no': 'မဟုတ်ပါ',
        'tied': 'ရမှတ်တူနေ၍ အနိုင်ရသူ မသတ်မှတ်နိုင်ပါ။',
        'confirm': 'ပွဲ {game} တွင် {winner} အနိုင်ရကြောင်း အတည်ပြုမလား။\nရမှတ် {score}\nအနိုင်ပွဲတိုး၍ ရမှတ်ပြန်စပြီး နောက်ပွဲစပါမည်။',
        'invalid': 'အမည်၊ အပေါင်းကိန်း ပွဲနံပါတ်နှင့် အနုတ်မဟုတ်သော အနိုင်ပွဲအရေအတွက် ထည့်ပါ။',
        'display_settings': 'မျက်နှာပြင် ဆက်တင်',
        'display_error': 'Windows မျက်နှာပြင် ဆက်တင်ကို စစ်ဆေးပါ။',
        'direction': 'ဘယ်/ညာသည် ဒိုင်လူကြီး ထိန်းချုပ်မျက်နှာပြင်အတိုင်း ဖြစ်သည်။',
        'single': 'မျက်နှာပြင်တစ်ခု',
        'help': 'လက်ပ်တော့ကို မော်နီတာ သို့မဟုတ် တီဗီနှင့် ချိတ်ဆက်ပြီး Windows တွင် Extend ကို ရွေးပါ။\nမျက်နှာပြင်နှစ်ခု၏ ရမှတ်များ ဆန့်ကျင်ဘက် အစီအစဉ်ဖြင့် တစ်ပြိုင်နက် ပြောင်းလဲပါမည်။',
        'shortcuts': 'ကီးဘုတ် ဖြတ်လမ်း',
        'developer': 'Whisker မှ ဖန်တီးသည်',
        'email': 'အီးမေးလ်',
        'free': 'ဤဆော့ဖ်ဝဲကို အခမဲ့ အသုံးပြုနိုင်ပါသည်။',
        'rights': 'မူပိုင်ခွင့်အားလုံး ရယူထားသည်။',
        'default_left': 'ရန်ကုန်',
        'default_right': 'မန္တလေး',
        'default_title': 'ကျောင်းအချင်းချင်း ပြိုင်ပွဲ'},
 'km': {'control': 'ការគ្រប់គ្រងអាជ្ញាកណ្ដាល',
        'audience': 'អេក្រង់ទស្សនិកជន',
        'left_plus': 'ឆ្វេង +1',
        'left_minus': 'ឆ្វេង -1',
        'swap': 'ប្ដូរខាង',
        'reset': 'កំណត់ពិន្ទុឡើងវិញ',
        'edit_names': 'កែឈ្មោះក្រុម',
        'fullscreen': 'ពេញអេក្រង់',
        'right_minus': 'ស្ដាំ -1',
        'right_plus': 'ស្ដាំ +1',
        'start': 'ចាប់ផ្ដើមម៉ោង',
        'pause': 'ផ្អាកម៉ោង',
        'reset_clock': 'កំណត់ម៉ោងឡើងវិញ',
        'record': 'កត់ត្រាវគ្គ',
        'settings': 'កំណត់ការប្រកួត',
        'instructions': 'របៀបប្រើ',
        'language': 'ភាសា',
        'about': 'អំពី',
        'left_name': 'ឈ្មោះក្រុមឆ្វេង',
        'right_name': 'ឈ្មោះក្រុមស្ដាំ',
        'match_title': 'ឈ្មោះការប្រកួត',
        'current_game': 'វគ្គបច្ចុប្បន្ន',
        'wins': 'វគ្គឈ្នះ',
        'game': 'វគ្គ {game}',
        'ok': 'យល់ព្រម',
        'cancel': 'បោះបង់',
        'yes': 'បាទ/ចាស',
        'no': 'ទេ',
        'tied': 'ពិន្ទុស្មើគ្នា មិនអាចកំណត់អ្នកឈ្នះបានទេ។',
        'confirm': 'បញ្ជាក់ថា {winner} ឈ្នះវគ្គ {game} ឬ?\nពិន្ទុ៖ {score}\nបន្ថែមវគ្គឈ្នះ កំណត់ពិន្ទុសូន្យ និងចាប់ផ្ដើមវគ្គបន្ទាប់។',
        'invalid': 'បញ្ចូលឈ្មោះ លេខវគ្គវិជ្ជមាន និងចំនួនវគ្គឈ្នះមិនអវិជ្ជមាន។',
        'display_settings': 'ការកំណត់អេក្រង់',
        'display_error': 'សូមពិនិត្យការកំណត់អេក្រង់ Windows។',
        'direction': 'ឆ្វេង/ស្ដាំ សំដៅលើអេក្រង់គ្រប់គ្រងអាជ្ញាកណ្ដាល។',
        'single': 'របៀបអេក្រង់តែមួយ',
        'help': 'ភ្ជាប់កុំព្យូទ័រយួរដៃទៅអេក្រង់ ឬទូរទស្សន៍ ហើយជ្រើស Extend ក្នុង Windows។\nពិន្ទុនៅអេក្រង់ទាំងពីរប្ដូរខាង និងធ្វើបច្ចុប្បន្នភាពភ្លាមៗ។',
        'shortcuts': 'គ្រាប់ចុចផ្លូវកាត់',
        'developer': 'បង្កើតដោយ Whisker',
        'email': 'អ៊ីមែល',
        'free': 'កម្មវិធីនេះផ្ដល់ជូនដោយឥតគិតថ្លៃ។',
        'rights': 'រក្សាសិទ្ធិគ្រប់យ៉ាង។',
        'default_left': 'ភ្នំពេញ',
        'default_right': 'សៀមរាប',
        'default_title': 'ការប្រកួតអន្តរសាលា'},
 'lo': {'control': 'ຄວບຄຸມກຳມະການ',
        'audience': 'ຈໍຜູ້ຊົມ',
        'left_plus': 'ຊ້າຍ +1',
        'left_minus': 'ຊ້າຍ -1',
        'swap': 'ສະຫຼັບ',
        'reset': 'ລ້າງຄະແນນ',
        'edit_names': 'ແກ້ຊື່ທີມ',
        'fullscreen': 'ເຕັມຈໍ',
        'right_minus': 'ຂວາ -1',
        'right_plus': 'ຂວາ +1',
        'start': 'ເລີ່ມຈັບເວລາ',
        'pause': 'ຢຸດເວລາຊົ່ວຄາວ',
        'reset_clock': 'ລ້າງເວລາ',
        'record': 'ບັນທຶກເກມ',
        'settings': 'ຕັ້ງຄ່າການແຂ່ງຂັນ',
        'instructions': 'ວິທີໃຊ້',
        'language': 'ພາສາ',
        'about': 'ກ່ຽວກັບ',
        'left_name': 'ຊື່ທີມຊ້າຍ',
        'right_name': 'ຊື່ທີມຂວາ',
        'match_title': 'ຊື່ການແຂ່ງຂັນ',
        'current_game': 'ເກມປັດຈຸບັນ',
        'wins': 'ເກມທີ່ຊະນະ',
        'game': 'ເກມ {game}',
        'ok': 'ຕົກລົງ',
        'cancel': 'ຍົກເລີກ',
        'yes': 'ແມ່ນ',
        'no': 'ບໍ່',
        'tied': 'ຄະແນນສະເໝີ ຍັງບໍ່ມີຜູ້ຊະນະ.',
        'confirm': 'ຢືນຢັນໃຫ້ {winner} ຊະນະເກມ {game} ບໍ?\nຄະແນນ {score}\nເພີ່ມໄຊຊະນະ ລ້າງຄະແນນ ແລະເລີ່ມເກມຖັດໄປ.',
        'invalid': 'ປ້ອນຊື່ ເລກເກມທີ່ເປັນບວກ ແລະຈຳນວນເກມຊະນະທີ່ບໍ່ຕິດລົບ.',
        'display_settings': 'ຕັ້ງຄ່າຈໍ',
        'display_error': 'ກວດສອບການຕັ້ງຄ່າຈໍ Windows.',
        'direction': 'ຊ້າຍ/ຂວາອີງຕາມຈໍຄວບຄຸມກຳມະການ.',
        'single': 'ໂໝດຈໍດຽວ',
        'help': 'ເຊື່ອມໂນ້ດບຸກກັບຈໍ ຫຼື ໂທລະທັດ ແລະເລືອກ Extend ໃນ Windows.\nຄະແນນສອງຈໍສະຫຼັບດ້ານແລະອັບເດດພ້ອມກັນ.',
        'shortcuts': 'ປຸ່ມລັດ',
        'developer': 'ພັດທະນາໂດຍ Whisker',
        'email': 'ອີເມວ',
        'free': 'ຊອບແວນີ້ໃຊ້ໄດ້ຟຣີ.',
        'rights': 'ສະຫງວນລິຂະສິດທັງໝົດ.',
        'default_left': 'ວຽງຈັນ',
        'default_right': 'ສະຫວັນນະເຂດ',
        'default_title': 'ການແຂ່ງຂັນລະຫວ່າງໂຮງຮຽນ'},
 'ar': {'control': 'تحكم الحكم',
        'audience': 'شاشة الجمهور',
        'left_plus': 'يسار +1',
        'left_minus': 'يسار -1',
        'swap': 'تبديل',
        'reset': 'تصفير النقاط',
        'edit_names': 'تعديل الفرق',
        'fullscreen': 'ملء الشاشة',
        'right_minus': 'يمين -1',
        'right_plus': 'يمين +1',
        'start': 'بدء المؤقت',
        'pause': 'إيقاف مؤقت',
        'reset_clock': 'تصفير الوقت',
        'record': 'تسجيل الجولة',
        'settings': 'إعدادات المباراة',
        'instructions': 'التعليمات',
        'language': 'اللغة',
        'about': 'حول',
        'left_name': 'اسم الفريق الأيسر',
        'right_name': 'اسم الفريق الأيمن',
        'match_title': 'اسم المباراة',
        'current_game': 'الجولة الحالية',
        'wins': 'الجولات الفائزة',
        'game': 'الجولة {game}',
        'ok': 'موافق',
        'cancel': 'إلغاء',
        'yes': 'نعم',
        'no': 'لا',
        'tied': 'النتيجة متعادلة ولا يمكن تحديد الفائز.',
        'confirm': 'هل تسجل {winner} فائزًا بالجولة {game}؟\nالنتيجة: {score}\nيضاف فوز وتُصفّر النقاط وتبدأ الجولة التالية.',
        'invalid': 'أدخل الاسم ورقم جولة موجبًا وعدد انتصارات غير سالب.',
        'display_settings': 'إعدادات العرض',
        'display_error': 'تحقق من إعدادات العرض في Windows.',
        'direction': 'اليسار واليمين حسب شاشة تحكم الحكم.',
        'single': 'وضع شاشة واحدة',
        'help': 'صل الحاسوب المحمول بشاشة أو تلفاز واختر توسيع العرض في Windows.\nتظهر النتائج بترتيب معكوس على الشاشتين وتتزامن فورًا.',
        'shortcuts': 'اختصارات لوحة المفاتيح',
        'developer': 'طوّره Whisker',
        'email': 'البريد الإلكتروني',
        'free': 'يُقدَّم هذا البرنامج مجانًا.',
        'rights': 'جميع الحقوق محفوظة.',
        'default_left': 'الرياض',
        'default_right': 'جدة',
        'default_title': 'مسابقة بين المدارس'},
 'hi': {'control': 'रेफरी नियंत्रण',
        'audience': 'दर्शक स्क्रीन',
        'left_plus': 'बायाँ +1',
        'left_minus': 'बायाँ -1',
        'swap': 'बदलें',
        'reset': 'स्कोर रीसेट',
        'edit_names': 'टीम नाम बदलें',
        'fullscreen': 'पूर्ण स्क्रीन',
        'right_minus': 'दायाँ -1',
        'right_plus': 'दायाँ +1',
        'start': 'समय शुरू',
        'pause': 'समय रोकें',
        'reset_clock': 'समय रीसेट',
        'record': 'गेम दर्ज करें',
        'settings': 'मैच सेटिंग',
        'instructions': 'निर्देश',
        'language': 'भाषा',
        'about': 'परिचय',
        'left_name': 'बाईं टीम का नाम',
        'right_name': 'दाईं टीम का नाम',
        'match_title': 'मैच का नाम',
        'current_game': 'वर्तमान गेम',
        'wins': 'जीते गए गेम',
        'game': 'गेम {game}',
        'ok': 'ठीक',
        'cancel': 'रद्द करें',
        'yes': 'हाँ',
        'no': 'नहीं',
        'tied': 'स्कोर बराबर है। विजेता तय नहीं किया जा सकता।',
        'confirm': 'गेम {game} का विजेता {winner} है?\nस्कोर: {score}\nजीत जोड़ें, स्कोर रीसेट करें और अगला गेम शुरू करें।',
        'invalid': 'नाम, धनात्मक गेम संख्या और गैर-ऋणात्मक जीत संख्या दर्ज करें।',
        'display_settings': 'डिस्प्ले सेटिंग',
        'display_error': 'Windows की डिस्प्ले सेटिंग जाँचें।',
        'direction': 'बायाँ/दायाँ रेफरी की नियंत्रण स्क्रीन के अनुसार है।',
        'single': 'एक स्क्रीन मोड',
        'help': 'लैपटॉप को मॉनिटर या टीवी से जोड़ें और Windows में Extend चुनें।\nदोनों स्क्रीन पर स्कोर उलटे क्रम में और तुरंत सिंक होते हैं।',
        'shortcuts': 'कीबोर्ड शॉर्टकट',
        'developer': 'Whisker द्वारा विकसित',
        'email': 'ईमेल',
        'free': 'यह सॉफ्टवेयर निःशुल्क उपलब्ध है।',
        'rights': 'सर्वाधिकार सुरक्षित।',
        'default_left': 'नई दिल्ली',
        'default_right': 'मुंबई',
        'default_title': 'अंतर-विद्यालय प्रतियोगिता'},
 'bn': {'control': 'রেফারি নিয়ন্ত্রণ',
        'audience': 'দর্শকের স্ক্রিন',
        'left_plus': 'বাম +1',
        'left_minus': 'বাম -1',
        'swap': 'বদল',
        'reset': 'স্কোর রিসেট',
        'edit_names': 'দলের নাম বদল',
        'fullscreen': 'পূর্ণ স্ক্রিন',
        'right_minus': 'ডান -1',
        'right_plus': 'ডান +1',
        'start': 'সময় শুরু',
        'pause': 'সময় বিরতি',
        'reset_clock': 'সময় রিসেট',
        'record': 'গেম রেকর্ড',
        'settings': 'ম্যাচ সেটিংস',
        'instructions': 'নির্দেশনা',
        'language': 'ভাষা',
        'about': 'সম্পর্কে',
        'left_name': 'বাম দলের নাম',
        'right_name': 'ডান দলের নাম',
        'match_title': 'ম্যাচের নাম',
        'current_game': 'বর্তমান গেম',
        'wins': 'জয়ী গেম',
        'game': 'গেম {game}',
        'ok': 'ঠিক আছে',
        'cancel': 'বাতিল',
        'yes': 'হ্যাঁ',
        'no': 'না',
        'tied': 'স্কোর সমান। বিজয়ী নির্ধারণ করা যায়নি।',
        'confirm': 'গেম {game} এ {winner} কে বিজয়ী হিসেবে রেকর্ড করবেন?\nস্কোর: {score}\nজয় যোগ করে স্কোর রিসেট ও পরের গেম শুরু হবে।',
        'invalid': 'নাম, ধনাত্মক গেম সংখ্যা এবং অঋণাত্মক জয়ের সংখ্যা লিখুন।',
        'display_settings': 'ডিসপ্লে সেটিংস',
        'display_error': 'Windows ডিসপ্লে সেটিংস পরীক্ষা করুন।',
        'direction': 'বাম/ডান রেফারির নিয়ন্ত্রণ স্ক্রিন অনুযায়ী।',
        'single': 'এক স্ক্রিন মোড',
        'help': 'ল্যাপটপের সঙ্গে মনিটর বা টিভি সংযোগ করে Windows-এ Extend নির্বাচন করুন।\nদুই স্ক্রিনে স্কোর বিপরীত ক্রমে দেখায় এবং সঙ্গে সঙ্গে সিঙ্ক হয়।',
        'shortcuts': 'কীবোর্ড শর্টকাট',
        'developer': 'Whisker-এর তৈরি',
        'email': 'ইমেইল',
        'free': 'এই সফটওয়্যারটি বিনামূল্যে দেওয়া হয়।',
        'rights': 'সর্বস্বত্ব সংরক্ষিত।',
        'default_left': 'ঢাকা',
        'default_right': 'চট্টগ্রাম',
        'default_title': 'আন্তঃস্কুল প্রতিযোগিতা'},
 'ur': {'control': 'ریفری کنٹرول',
        'audience': 'تماشائیوں کی اسکرین',
        'left_plus': 'بائیں +1',
        'left_minus': 'بائیں -1',
        'swap': 'تبدیل کریں',
        'reset': 'اسکور صفر کریں',
        'edit_names': 'ٹیم کے نام بدلیں',
        'fullscreen': 'پوری اسکرین',
        'right_minus': 'دائیں -1',
        'right_plus': 'دائیں +1',
        'start': 'وقت شروع',
        'pause': 'وقت روکیں',
        'reset_clock': 'وقت صفر کریں',
        'record': 'گیم درج کریں',
        'settings': 'میچ کی ترتیبات',
        'instructions': 'ہدایات',
        'language': 'زبان',
        'about': 'تعارف',
        'left_name': 'بائیں ٹیم کا نام',
        'right_name': 'دائیں ٹیم کا نام',
        'match_title': 'میچ کا نام',
        'current_game': 'موجودہ گیم',
        'wins': 'جیتی ہوئی گیمز',
        'game': 'گیم {game}',
        'ok': 'ٹھیک ہے',
        'cancel': 'منسوخ',
        'yes': 'ہاں',
        'no': 'نہیں',
        'tied': 'اسکور برابر ہے، فاتح مقرر نہیں کیا جا سکتا۔',
        'confirm': 'کیا گیم {game} میں {winner} کو فاتح درج کریں؟\nاسکور: {score}\nایک جیت شامل کرکے اسکور صفر ہوگا اور اگلی گیم شروع ہوگی۔',
        'invalid': 'نام، مثبت گیم نمبر اور غیر منفی جیت کی تعداد درج کریں۔',
        'display_settings': 'ڈسپلے کی ترتیبات',
        'display_error': 'Windows کی ڈسپلے ترتیبات چیک کریں۔',
        'direction': 'بائیں اور دائیں ریفری کی کنٹرول اسکرین کے مطابق ہیں۔',
        'single': 'ایک اسکرین موڈ',
        'help': 'لیپ ٹاپ کو مانیٹر یا ٹی وی سے جوڑیں اور Windows میں Extend منتخب کریں۔\nدونوں اسکرینوں پر اسکور الٹی ترتیب میں اور فوری مطابقت کے ساتھ دکھائی دیتے ہیں۔',
        'shortcuts': 'کی بورڈ شارٹ کٹس',
        'developer': 'Whisker کا تیار کردہ',
        'email': 'ای میل',
        'free': 'یہ سافٹ ویئر مفت فراہم کیا جاتا ہے۔',
        'rights': 'جملہ حقوق محفوظ ہیں۔',
        'default_left': 'کراچی',
        'default_right': 'لاہور',
        'default_title': 'بین المدارس مقابلہ'},
 'de': {       'control': 'Schiedsrichtersteuerung',
        'audience': 'Zuschaueranzeige',
        'left_plus': 'Links +1',
        'left_minus': 'Links -1',
        'swap': 'Seiten tauschen',
        'reset': 'Punkte zurücksetzen',
        'edit_names': 'Teams bearbeiten',
        'fullscreen': 'Vollbild',
        'right_minus': 'Rechts -1',
        'right_plus': 'Rechts +1',
        'start': 'Timer starten',
        'pause': 'Timer pausieren',
        'reset_clock': 'Timer zurücksetzen',
        'record': 'Satz erfassen',
        'settings': 'Spieleinstellungen',
        'instructions': 'Anleitung',
        'language': 'Sprache',
        'about': 'Über das Programm',
        'left_name': 'Name des linken Teams',
        'right_name': 'Name des rechten Teams',
        'match_title': 'Wettbewerbsname',
        'current_game': 'Aktueller Satz',
        'wins': 'Gewonnene Sätze',
        'game': 'Satz {game}',
        'ok': 'OK',
        'cancel': 'Abbrechen',
        'yes': 'Ja',
        'no': 'Nein',
        'tied': 'Die Punktestände sind gleich. Es kann kein Sieger erfasst werden.',
        'confirm': '{winner} als Sieger von Satz {game} erfassen?\nPunktestand: {score}\nDer Sieger erhält einen Satzgewinn, die Punkte werden zurückgesetzt und der nächste Satz beginnt.',
        'invalid': 'Geben Sie einen Wettbewerbsnamen, eine positive Satznummer und nichtnegative Anzahlen gewonnener Sätze '
                   'ein.',
        'display_settings': 'Anzeigeeinstellungen',
        'display_error': 'Überprüfen Sie die Windows-Anzeigeeinstellungen.',
        'direction': 'Links und rechts beziehen sich auf die Schiedsrichteranzeige.',
        'single': 'Einzelbildschirmmodus',
        'help': 'Verbinden Sie einen Laptop mit einem externen Monitor oder Fernseher und wählen Sie in den Windows-Anzeigeeinstellungen „Erweitern“.\nSchiedsrichter und Zuschauer sehen die Punktestände in umgekehrter Reihenfolge und in Echtzeit synchronisiert.',
        'shortcuts': 'Tastenkürzel',
        'developer': 'Entwickelt von Whisker',
        'email': 'E-Mail',
        'free': 'Diese Software wird kostenlos bereitgestellt.',
        'rights': 'Alle Rechte vorbehalten.',
        'default_left': 'Berlin',
        'default_right': 'Hamburg',
        'default_title': 'Schulübergreifender Wettbewerb'},
 'ja': {       'control': '審判操作画面',
        'audience': '観客表示画面',
        'left_plus': '左 +1',
        'left_minus': '左 -1',
        'swap': '左右入替',
        'reset': '得点リセット',
        'edit_names': 'チーム編集',
        'fullscreen': '全画面表示',
        'right_minus': '右 -1',
        'right_plus': '右 +1',
        'start': '計時開始',
        'pause': '計時一時停止',
        'reset_clock': 'タイマーリセット',
        'record': 'セットを記録',
        'settings': '試合設定',
        'instructions': '使い方',
        'language': '言語',
        'about': 'このソフトについて',
        'left_name': '左チーム名',
        'right_name': '右チーム名',
        'match_title': '大会名',
        'current_game': '現在のセット',
        'wins': '勝利セット数',
        'game': '第 {game} セット',
        'ok': '確定',
        'cancel': 'キャンセル',
        'yes': 'はい',
        'no': 'いいえ',
        'tied': '同点のため、勝者を記録できません。',
        'confirm': '第 {game} セットの勝者を {winner} として記録しますか？\n得点：{score}\n勝者の勝利セット数を1増やし、得点をリセットして次のセットを開始します。',
        'invalid': '大会名、正の整数のセット番号、0以上の整数の勝利セット数を入力してください。',
        'display_settings': '画面設定',
        'display_error': 'Windows のディスプレイ設定を確認してください。',
        'direction': '左右は審判操作画面を基準とします。',
        'single': '単一画面モード',
        'help': 'ノートパソコンを外部モニターまたはテレビに接続し、Windows のディスプレイ設定で「拡張」を選択してください。\n審判側と観客側では得点の左右が反転し、リアルタイムで同期されます。',
        'shortcuts': 'キーボードショートカット',
        'developer': '開発：Whisker',
        'email': 'メール',
        'free': '本ソフトウェアは無料で提供されています。',
        'rights': 'すべての権利を保有します。',
        'default_left': '東京',
        'default_right': '大阪',
        'default_title': '学校対抗競技大会'},
 'ko': {       'control': '심판 조작 화면',
        'audience': '관중 표시 화면',
        'left_plus': '왼쪽 +1',
        'left_minus': '왼쪽 -1',
        'swap': '좌우 교체',
        'reset': '점수 초기화',
        'edit_names': '팀 편집',
        'fullscreen': '전체 화면',
        'right_minus': '오른쪽 -1',
        'right_plus': '오른쪽 +1',
        'start': '타이머 시작',
        'pause': '타이머 일시 정지',
        'reset_clock': '타이머 초기화',
        'record': '세트 기록',
        'settings': '경기 설정',
        'instructions': '사용 방법',
        'language': '언어',
        'about': '프로그램 정보',
        'left_name': '왼쪽 팀 이름',
        'right_name': '오른쪽 팀 이름',
        'match_title': '대회명',
        'current_game': '현재 세트',
        'wins': '승리 세트 수',
        'game': '제 {game} 세트',
        'ok': '확인',
        'cancel': '취소',
        'yes': '예',
        'no': '아니요',
        'tied': '동점이므로 승자를 기록할 수 없습니다.',
        'confirm': '{winner} 팀을 제 {game} 세트의 승자로 기록하시겠습니까?\n점수: {score}\n승리 팀의 승리 세트 수가 1 증가하고 점수가 초기화되며 다음 세트가 시작됩니다.',
        'invalid': '대회명, 양의 정수인 세트 번호, 0 이상의 정수인 승리 세트 수를 입력하세요.',
        'display_settings': '디스플레이 설정',
        'display_error': 'Windows 디스플레이 설정을 확인하세요.',
        'direction': '좌우는 심판 조작 화면을 기준으로 합니다.',
        'single': '단일 화면 모드',
        'help': '노트북을 외부 모니터 또는 TV에 연결하고 Windows 디스플레이 설정에서 ‘확장’을 선택하세요.\n심판과 관중 화면은 점수가 좌우 반대로 표시되며 실시간으로 동기화됩니다.',
        'shortcuts': '키보드 단축키',
        'developer': '개발: Whisker',
        'email': '이메일',
        'free': '이 소프트웨어는 무료로 제공됩니다.',
        'rights': '모든 권리 보유.',
        'default_left': '서울',
        'default_right': '부산',
        'default_title': '학교 대항 대회'},
 'ru': {       'control': 'Пульт судьи',
        'audience': 'Экран зрителей',
        'left_plus': 'Слева +1',
        'left_minus': 'Слева -1',
        'swap': 'Сменить стороны',
        'reset': 'Сбросить счёт',
        'edit_names': 'Изменить команды',
        'fullscreen': 'На весь экран',
        'right_minus': 'Справа -1',
        'right_plus': 'Справа +1',
        'start': 'Запустить таймер',
        'pause': 'Пауза таймера',
        'reset_clock': 'Сбросить таймер',
        'record': 'Записать партию',
        'settings': 'Настройки матча',
        'instructions': 'Инструкция',
        'language': 'Язык',
        'about': 'О программе',
        'left_name': 'Название левой команды',
        'right_name': 'Название правой команды',
        'match_title': 'Название соревнования',
        'current_game': 'Текущая партия',
        'wins': 'Выиграно партий',
        'game': 'Партия {game}',
        'ok': 'ОК',
        'cancel': 'Отмена',
        'yes': 'Да',
        'no': 'Нет',
        'tied': 'Счёт равный. Нельзя записать победителя.',
        'confirm': 'Записать {winner} как победителя партии {game}?\nСчёт: {score}\nПобедителю будет засчитана одна партия, счёт обнулится и начнётся следующая партия.',
        'invalid': 'Введите название соревнования, положительный целый номер партии и неотрицательное целое количество '
                   'выигранных партий.',
        'display_settings': 'Настройки экрана',
        'display_error': 'Проверьте настройки дисплея Windows.',
        'direction': 'Левая и правая стороны определяются по экрану судьи.',
        'single': 'Режим одного экрана',
        'help': 'Подключите ноутбук к внешнему монитору или телевизору и выберите «Расширить» в настройках дисплея Windows.\nНа экранах судьи и зрителей счёт отображается в обратном порядке и синхронизируется в реальном времени.',
        'shortcuts': 'Сочетания клавиш',
        'developer': 'Разработано Whisker',
        'email': 'Электронная почта',
        'free': 'Эта программа предоставляется бесплатно.',
        'rights': 'Все права защищены.',
        'default_left': 'Москва',
        'default_right': 'Санкт-Петербург',
        'default_title': 'Межшкольные соревнования'},
 'nl': {       'control': 'Scheidsrechtersbediening',
        'audience': 'Publieksweergave',
        'left_plus': 'Links +1',
        'left_minus': 'Links -1',
        'swap': 'Wisselen',
        'reset': 'Score wissen',
        'edit_names': 'Teams bewerken',
        'fullscreen': 'Volledig scherm',
        'right_minus': 'Rechts -1',
        'right_plus': 'Rechts +1',
        'start': 'Timer starten',
        'pause': 'Timer pauzeren',
        'reset_clock': 'Timer resetten',
        'record': 'Set registreren',
        'settings': 'Wedstrijdinstellingen',
        'instructions': 'Handleiding',
        'language': 'Taal',
        'about': 'Over',
        'left_name': 'Naam linkerteam',
        'right_name': 'Naam rechterteam',
        'match_title': 'Wedstrijdnaam',
        'current_game': 'Huidige set',
        'wins': 'Gewonnen sets',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Annuleren',
        'yes': 'Ja',
        'no': 'Nee',
        'tied': 'De stand is gelijk. Er kan geen winnaar worden geregistreerd.',
        'confirm': '{winner} als winnaar van set {game} registreren?\nStand: {score}\nDe winnaar krijgt één set, de score wordt gewist en de volgende set begint.',
        'invalid': 'Voer een wedstrijdnaam, positief setnummer en niet-negatieve gehele winsttotalen in.',
        'display_settings': 'Beeldscherminstellingen',
        'display_error': 'Controleer de Windows-beeldscherminstellingen.',
        'direction': 'Links en rechts gelden voor het scheidsrechtersscherm.',
        'single': 'Modus met één scherm',
        'help': 'Sluit een externe monitor of tv aan op de laptop en kies Uitbreiden in Windows.\nDe scores van scheidsrechter en publiek staan omgekeerd en worden direct gesynchroniseerd.',
        'shortcuts': 'Sneltoetsen',
        'developer': 'Ontwikkeld door Whisker',
        'email': 'E-mail',
        'free': 'Deze software is gratis.',
        'rights': 'Alle rechten voorbehouden.',
        'default_left': 'Amsterdam',
        'default_right': 'Rotterdam',
        'default_title': 'Interschoolwedstrijd'},
 'sv': {       'control': 'Domarkontroll',
        'audience': 'Publikvisning',
        'left_plus': 'Vänster +1',
        'left_minus': 'Vänster -1',
        'swap': 'Byt sida',
        'reset': 'Nollställ poäng',
        'edit_names': 'Redigera lag',
        'fullscreen': 'Helskärm',
        'right_minus': 'Höger -1',
        'right_plus': 'Höger +1',
        'start': 'Starta tidtagning',
        'pause': 'Pausa tidtagning',
        'reset_clock': 'Nollställ timer',
        'record': 'Registrera set',
        'settings': 'Matchinställningar',
        'instructions': 'Instruktioner',
        'language': 'Språk',
        'about': 'Om',
        'left_name': 'Vänster lagnamn',
        'right_name': 'Höger lagnamn',
        'match_title': 'Matchnamn',
        'current_game': 'Aktuellt set',
        'wins': 'Vunna set',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Avbryt',
        'yes': 'Ja',
        'no': 'Nej',
        'tied': 'Poängen är lika. Ingen vinnare kan registreras.',
        'confirm': 'Registrera {winner} som vinnare av set {game}?\nPoäng: {score}\nVinnaren får ett set, poängen nollställs och nästa set börjar.',
        'invalid': 'Ange matchnamn, positivt setnummer och icke-negativa heltal för vunna set.',
        'display_settings': 'Bildskärmsinställningar',
        'display_error': 'Kontrollera bildskärmsinställningarna i Windows.',
        'direction': 'Vänster och höger utgår från domarens skärm.',
        'single': 'Enskärmsläge',
        'help': 'Anslut en bärbar dator till en extern bildskärm eller TV och välj Utöka i Windows.\nPoängen visas omvänt för domaren och publiken och synkroniseras direkt.',
        'shortcuts': 'Kortkommandon',
        'developer': 'Utvecklad av Whisker',
        'email': 'E-post',
        'free': 'Programmet är kostnadsfritt.',
        'rights': 'Alla rättigheter förbehållna.',
        'default_left': 'Stockholm',
        'default_right': 'Göteborg',
        'default_title': 'Skoltävling'},
 'nb': {       'control': 'Dommerstyring',
        'audience': 'Publikumsvisning',
        'left_plus': 'Venstre +1',
        'left_minus': 'Venstre -1',
        'swap': 'Bytt side',
        'reset': 'Nullstill poeng',
        'edit_names': 'Rediger lag',
        'fullscreen': 'Fullskjerm',
        'right_minus': 'Høyre -1',
        'right_plus': 'Høyre +1',
        'start': 'Start tidtaking',
        'pause': 'Pause tidtaking',
        'reset_clock': 'Nullstill tid',
        'record': 'Registrer sett',
        'settings': 'Kampinnstillinger',
        'instructions': 'Bruksanvisning',
        'language': 'Språk',
        'about': 'Om',
        'left_name': 'Navn på venstre lag',
        'right_name': 'Navn på høyre lag',
        'match_title': 'Kampnavn',
        'current_game': 'Gjeldende sett',
        'wins': 'Vunne sett',
        'game': 'Sett {game}',
        'ok': 'OK',
        'cancel': 'Avbryt',
        'yes': 'Ja',
        'no': 'Nei',
        'tied': 'Poengstillingen er lik. Ingen vinner kan registreres.',
        'confirm': 'Registrere {winner} som vinner av sett {game}?\nPoeng: {score}\nVinneren får ett sett, poengene nullstilles og neste sett begynner.',
        'invalid': 'Angi kampnavn, positivt settnummer og ikke-negative heltall for vunne sett.',
        'display_settings': 'Skjerminnstillinger',
        'display_error': 'Kontroller skjerminnstillingene i Windows.',
        'direction': 'Venstre og høyre gjelder dommerskjermen.',
        'single': 'Enskjermmodus',
        'help': 'Koble en bærbar PC til en ekstern skjerm eller TV, og velg Utvid i Windows.\nDommeren og publikum ser poengene i omvendt rekkefølge synkronisert i sanntid.',
        'shortcuts': 'Hurtigtaster',
        'developer': 'Utviklet av Whisker',
        'email': 'E-post',
        'free': 'Programvaren er gratis.',
        'rights': 'Alle rettigheter forbeholdt.',
        'default_left': 'Oslo',
        'default_right': 'Bergen',
        'default_title': 'Skolekonkurranse'},
 'da': {       'control': 'Dommerstyring',
        'audience': 'Publikumsvisning',
        'left_plus': 'Venstre +1',
        'left_minus': 'Venstre -1',
        'swap': 'Byt side',
        'reset': 'Nulstil point',
        'edit_names': 'Rediger hold',
        'fullscreen': 'Fuld skærm',
        'right_minus': 'Højre -1',
        'right_plus': 'Højre +1',
        'start': 'Start timer',
        'pause': 'Sæt timer på pause',
        'reset_clock': 'Nulstil timer',
        'record': 'Registrer sæt',
        'settings': 'Kampindstillinger',
        'instructions': 'Vejledning',
        'language': 'Sprog',
        'about': 'Om',
        'left_name': 'Venstre holdnavn',
        'right_name': 'Højre holdnavn',
        'match_title': 'Kampnavn',
        'current_game': 'Aktuelt sæt',
        'wins': 'Vundne sæt',
        'game': 'Sæt {game}',
        'ok': 'OK',
        'cancel': 'Annuller',
        'yes': 'Ja',
        'no': 'Nej',
        'tied': 'Pointene står lige. Ingen vinder kan registreres.',
        'confirm': 'Registrer {winner} som vinder af sæt {game}?\nPoint: {score}\nVinderen får ét sæt, point nulstilles, og næste sæt begynder.',
        'invalid': 'Indtast kampnavn, positivt sætnummer og ikke-negative heltal for vundne sæt.',
        'display_settings': 'Skærmindstillinger',
        'display_error': 'Kontrollér skærmindstillingerne i Windows.',
        'direction': 'Venstre og højre gælder dommerskærmen.',
        'single': 'Enkelt skærm',
        'help': 'Tilslut en bærbar computer til en ekstern skærm eller et TV, og vælg Udvid i Windows.\nDommerens og publikums point vises omvendt og synkroniseres i realtid.',
        'shortcuts': 'Tastaturgenveje',
        'developer': 'Udviklet af Whisker',
        'email': 'E-mail',
        'free': 'Programmet er gratis.',
        'rights': 'Alle rettigheder forbeholdes.',
        'default_left': 'København',
        'default_right': 'Aarhus',
        'default_title': 'Skolekonkurrence'},
 'fi': {       'control': 'Tuomarin ohjaus',
        'audience': 'Yleisön näyttö',
        'left_plus': 'Vasen +1',
        'left_minus': 'Vasen -1',
        'swap': 'Vaihda puolta',
        'reset': 'Nollaa pisteet',
        'edit_names': 'Muokkaa joukkueita',
        'fullscreen': 'Koko näyttö',
        'right_minus': 'Oikea -1',
        'right_plus': 'Oikea +1',
        'start': 'Käynnistä ajastin',
        'pause': 'Keskeytä ajastin',
        'reset_clock': 'Nollaa ajastin',
        'record': 'Kirjaa erä',
        'settings': 'Otteluasetukset',
        'instructions': 'Ohjeet',
        'language': 'Kieli',
        'about': 'Tietoja',
        'left_name': 'Vasemman joukkueen nimi',
        'right_name': 'Oikean joukkueen nimi',
        'match_title': 'Ottelun nimi',
        'current_game': 'Nykyinen erä',
        'wins': 'Voitetut erät',
        'game': 'Erä {game}',
        'ok': 'OK',
        'cancel': 'Peruuta',
        'yes': 'Kyllä',
        'no': 'Ei',
        'tied': 'Pisteet ovat tasan. Voittajaa ei voi kirjata.',
        'confirm': 'Kirjataanko {winner} erän {game} voittajaksi?\nPisteet: {score}\nVoittajalle kirjataan yksi erävoitto, pisteet nollataan ja seuraava erä alkaa.',
        'invalid': 'Anna ottelun nimi, positiivinen eränumero ja ei-negatiiviset kokonaisluvut erävoitoille.',
        'display_settings': 'Näyttöasetukset',
        'display_error': 'Tarkista Windowsin näyttöasetukset.',
        'direction': 'Vasen ja oikea määräytyvät tuomarin näytön mukaan.',
        'single': 'Yhden näytön tila',
        'help': 'Liitä kannettava ulkoiseen näyttöön tai televisioon ja valitse Windowsissa Laajenna.\nTuomarin ja yleisön pisteet näkyvät käänteisessä järjestyksessä ja päivittyvät reaaliajassa.',
        'shortcuts': 'Pikanäppäimet',
        'developer': 'Kehittäjä: Whisker',
        'email': 'Sähköposti',
        'free': 'Ohjelmisto on maksuton.',
        'rights': 'Kaikki oikeudet pidätetään.',
        'default_left': 'Helsinki',
        'default_right': 'Tampere',
        'default_title': 'Koulujen välinen kilpailu'},
 'is': {       'control': 'Stjórn dómara',
        'audience': 'Áhorfendaskjár',
        'left_plus': 'Vinstri +1',
        'left_minus': 'Vinstri -1',
        'swap': 'Skipta um hlið',
        'reset': 'Núllstilla stig',
        'edit_names': 'Breyta liðum',
        'fullscreen': 'Heilskjár',
        'right_minus': 'Hægri -1',
        'right_plus': 'Hægri +1',
        'start': 'Ræsa tímamæli',
        'pause': 'Gera hlé',
        'reset_clock': 'Núllstilla tímamæli',
        'record': 'Skrá lotu',
        'settings': 'Leikstillingar',
        'instructions': 'Leiðbeiningar',
        'language': 'Tungumál',
        'about': 'Um forritið',
        'left_name': 'Nafn vinstra liðs',
        'right_name': 'Nafn hægra liðs',
        'match_title': 'Heiti leiks',
        'current_game': 'Núverandi lota',
        'wins': 'Unnar lotur',
        'game': 'Lota {game}',
        'ok': 'Í lagi',
        'cancel': 'Hætta við',
        'yes': 'Já',
        'no': 'Nei',
        'tied': 'Stigin eru jöfn. Ekki er hægt að skrá sigurvegara.',
        'confirm': 'Skrá {winner} sem sigurvegara lotu {game}?\nStig: {score}\nSigurvegarinn fær eina lotu, stigin eru núllstillt og næsta lota hefst.',
        'invalid': 'Sláðu inn heiti leiks, jákvæða lotutölu og óneikvæðar heiltölur fyrir unnar lotur.',
        'display_settings': 'Skjástillingar',
        'display_error': 'Athugaðu skjástillingar Windows.',
        'direction': 'Vinstri og hægri miðast við skjá dómara.',
        'single': 'Einn skjár',
        'help': 'Tengdu fartölvu við ytri skjá eða sjónvarp og veldu Extend í Windows.\nSkor dómara og áhorfenda birtast í öfugri röð og samstillast í rauntíma.',
        'shortcuts': 'Flýtilyklar',
        'developer': 'Þróað af Whisker',
        'email': 'Netfang',
        'free': 'Þessi hugbúnaður er ókeypis.',
        'rights': 'Allur réttur áskilinn.',
        'default_left': 'Reykjavík',
        'default_right': 'Akureyri',
        'default_title': 'Keppni milli skóla'},
 'it': {       'control': 'Controllo arbitro',
        'audience': 'Schermo pubblico',
        'left_plus': 'Sinistra +1',
        'left_minus': 'Sinistra -1',
        'swap': 'Scambia lati',
        'reset': 'Azzera punteggio',
        'edit_names': 'Modifica squadre',
        'fullscreen': 'Schermo intero',
        'right_minus': 'Destra -1',
        'right_plus': 'Destra +1',
        'start': 'Avvia timer',
        'pause': 'Pausa timer',
        'reset_clock': 'Azzera timer',
        'record': 'Registra set',
        'settings': 'Impostazioni partita',
        'instructions': 'Istruzioni',
        'language': 'Lingua',
        'about': 'Informazioni',
        'left_name': 'Nome squadra sinistra',
        'right_name': 'Nome squadra destra',
        'match_title': 'Titolo partita',
        'current_game': 'Set corrente',
        'wins': 'Set vinti',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Annulla',
        'yes': 'Sì',
        'no': 'No',
        'tied': 'Il punteggio è in parità. Non è possibile registrare un vincitore.',
        'confirm': 'Registrare {winner} come vincitore del set {game}?\nPunteggio: {score}\nIl vincitore ottiene un set, il punteggio si azzera e inizia il prossimo set.',
        'invalid': 'Inserisci il titolo, un numero di set positivo e numeri interi non negativi per i set vinti.',
        'display_settings': 'Impostazioni schermo',
        'display_error': 'Controlla le impostazioni dello schermo di Windows.',
        'direction': "Sinistra e destra si riferiscono allo schermo dell'arbitro.",
        'single': 'Modalità schermo singolo',
        'help': "Collega un portatile a un monitor esterno o TV e seleziona Estendi nelle impostazioni di Windows.\nI punteggi dell'arbitro e del pubblico sono invertiti e sincronizzati in tempo reale.",
        'shortcuts': 'Scorciatoie da tastiera',
        'developer': 'Sviluppato da Whisker',
        'email': 'E-mail',
        'free': 'Questo software è gratuito.',
        'rights': 'Tutti i diritti riservati.',
        'default_left': 'Roma',
        'default_right': 'Milano',
        'default_title': 'Competizione interscolastica'},
 'el': {       'control': 'Έλεγχος διαιτητή',
        'audience': 'Οθόνη θεατών',
        'left_plus': 'Αριστερά +1',
        'left_minus': 'Αριστερά -1',
        'swap': 'Αλλαγή πλευρών',
        'reset': 'Μηδενισμός σκορ',
        'edit_names': 'Επεξεργασία ομάδων',
        'fullscreen': 'Πλήρης οθόνη',
        'right_minus': 'Δεξιά -1',
        'right_plus': 'Δεξιά +1',
        'start': 'Έναρξη χρονομέτρου',
        'pause': 'Παύση χρονομέτρου',
        'reset_clock': 'Μηδενισμός χρονομέτρου',
        'record': 'Καταγραφή σετ',
        'settings': 'Ρυθμίσεις αγώνα',
        'instructions': 'Οδηγίες',
        'language': 'Γλώσσα',
        'about': 'Πληροφορίες',
        'left_name': 'Όνομα αριστερής ομάδας',
        'right_name': 'Όνομα δεξιάς ομάδας',
        'match_title': 'Τίτλος αγώνα',
        'current_game': 'Τρέχον σετ',
        'wins': 'Κερδισμένα σετ',
        'game': 'Σετ {game}',
        'ok': 'OK',
        'cancel': 'Ακύρωση',
        'yes': 'Ναι',
        'no': 'Όχι',
        'tied': 'Ισοπαλία στο σκορ. Δεν μπορεί να καταγραφεί νικητής.',
        'confirm': 'Να καταγραφεί η ομάδα {winner} ως νικήτρια του σετ {game};\nΣκορ: {score}\nΠροστίθεται ένα κερδισμένο σετ, το σκορ μηδενίζεται και αρχίζει το επόμενο σετ.',
        'invalid': 'Εισαγάγετε τίτλο, θετικό αριθμό σετ και μη αρνητικούς ακέραιους για τα κερδισμένα σετ.',
        'display_settings': 'Ρυθμίσεις οθόνης',
        'display_error': 'Ελέγξτε τις ρυθμίσεις οθόνης των Windows.',
        'direction': 'Αριστερά και δεξιά αναφέρονται στην οθόνη διαιτητή.',
        'single': 'Λειτουργία μίας οθόνης',
        'help': 'Συνδέστε τον φορητό υπολογιστή σε εξωτερική οθόνη ή τηλεόραση και επιλέξτε Επέκταση στα Windows.\nΤα σκορ διαιτητή και θεατών εμφανίζονται αντίστροφα και συγχρονίζονται σε πραγματικό χρόνο.',
        'shortcuts': 'Συντομεύσεις πληκτρολογίου',
        'developer': 'Ανάπτυξη από Whisker',
        'email': 'Email',
        'free': 'Το λογισμικό παρέχεται δωρεάν.',
        'rights': 'Με επιφύλαξη παντός δικαιώματος.',
        'default_left': 'Αθήνα',
        'default_right': 'Θεσσαλονίκη',
        'default_title': 'Διασχολικός διαγωνισμός'},
 'sr': {       'control': 'Судијска контрола',
        'audience': 'Екран за публику',
        'left_plus': 'Лево +1',
        'left_minus': 'Лево -1',
        'swap': 'Замени стране',
        'reset': 'Поништи резултат',
        'edit_names': 'Уреди екипе',
        'fullscreen': 'Цео екран',
        'right_minus': 'Десно -1',
        'right_plus': 'Десно +1',
        'start': 'Покрени тајмер',
        'pause': 'Паузирај тајмер',
        'reset_clock': 'Ресетуј тајмер',
        'record': 'Упиши сет',
        'settings': 'Подешавања меча',
        'instructions': 'Упутство',
        'language': 'Језик',
        'about': 'О програму',
        'left_name': 'Назив леве екипе',
        'right_name': 'Назив десне екипе',
        'match_title': 'Назив меча',
        'current_game': 'Тренутни сет',
        'wins': 'Освојени сетови',
        'game': 'Сет {game}',
        'ok': 'У реду',
        'cancel': 'Откажи',
        'yes': 'Да',
        'no': 'Не',
        'tied': 'Резултат је изједначен. Победник се не може уписати.',
        'confirm': 'Уписати {winner} као победника сета {game}?\nРезултат: {score}\nПобеднику се додаје сет, поени се поништавају и почиње следећи сет.',
        'invalid': 'Унесите назив меча, позитиван број сета и ненегативне целе бројеве освојених сетова.',
        'display_settings': 'Подешавања екрана',
        'display_error': 'Проверите подешавања екрана у Windows-у.',
        'direction': 'Лево и десно се односе на екран судије.',
        'single': 'Један екран',
        'help': 'Повежите лаптоп са спољним монитором или телевизором и изаберите Extend у Windows-у.\nРезултати на екранима судије и публике су обрнути и синхронизовани у реалном времену.',
        'shortcuts': 'Пречице на тастатури',
        'developer': 'Развио Whisker',
        'email': 'Е-пошта',
        'free': 'Овај софтвер је бесплатан.',
        'rights': 'Сва права задржана.',
        'default_left': 'Београд',
        'default_right': 'Нови Сад',
        'default_title': 'Међушколско такмичење'},
 'hr': {       'control': 'Sudačko upravljanje',
        'audience': 'Zaslon za publiku',
        'left_plus': 'Lijevo +1',
        'left_minus': 'Lijevo -1',
        'swap': 'Zamijeni strane',
        'reset': 'Poništi bodove',
        'edit_names': 'Uredi ekipe',
        'fullscreen': 'Cijeli zaslon',
        'right_minus': 'Desno -1',
        'right_plus': 'Desno +1',
        'start': 'Pokreni mjerač vremena',
        'pause': 'Pauziraj mjerač',
        'reset_clock': 'Poništi mjerač',
        'record': 'Zabilježi set',
        'settings': 'Postavke utakmice',
        'instructions': 'Upute',
        'language': 'Jezik',
        'about': 'O programu',
        'left_name': 'Naziv lijeve ekipe',
        'right_name': 'Naziv desne ekipe',
        'match_title': 'Naziv utakmice',
        'current_game': 'Trenutačni set',
        'wins': 'Osvojeni setovi',
        'game': 'Set {game}',
        'ok': 'U redu',
        'cancel': 'Odustani',
        'yes': 'Da',
        'no': 'Ne',
        'tied': 'Rezultat je izjednačen. Pobjednik se ne može zabilježiti.',
        'confirm': 'Zabilježiti {winner} kao pobjednika seta {game}?\nRezultat: {score}\nPobjedniku se dodaje set, bodovi se poništavaju i počinje sljedeći set.',
        'invalid': 'Unesite naziv utakmice, pozitivan broj seta i nenegativne cijele brojeve osvojenih setova.',
        'display_settings': 'Postavke zaslona',
        'display_error': 'Provjerite postavke zaslona u sustavu Windows.',
        'direction': 'Lijevo i desno odnose se na zaslon suca.',
        'single': 'Jedan zaslon',
        'help': 'Priključite prijenosno računalo na vanjski monitor ili TV i odaberite Proširi u sustavu Windows.\nRezultati suca i publike prikazuju se obrnuto i sinkroniziraju odmah.',
        'shortcuts': 'Tipkovni prečaci',
        'developer': 'Izradio Whisker',
        'email': 'E-pošta',
        'free': 'Ovaj je softver besplatan.',
        'rights': 'Sva prava pridržana.',
        'default_left': 'Zagreb',
        'default_right': 'Split',
        'default_title': 'Međuškolsko natjecanje'},
 'ca': {       'control': "Control de l'àrbitre",
        'audience': 'Pantalla del públic',
        'left_plus': 'Esquerra +1',
        'left_minus': 'Esquerra -1',
        'swap': 'Intercanvia costats',
        'reset': 'Reinicia punts',
        'edit_names': 'Edita equips',
        'fullscreen': 'Pantalla completa',
        'right_minus': 'Dreta -1',
        'right_plus': 'Dreta +1',
        'start': 'Inicia temporitzador',
        'pause': 'Pausa temporitzador',
        'reset_clock': 'Reinicia temporitzador',
        'record': 'Registra el set',
        'settings': 'Configuració del partit',
        'instructions': 'Instruccions',
        'language': 'Idioma',
        'about': 'Quant a',
        'left_name': "Nom de l'equip esquerre",
        'right_name': "Nom de l'equip dret",
        'match_title': 'Títol del partit',
        'current_game': 'Set actual',
        'wins': 'Sets guanyats',
        'game': 'Set {game}',
        'ok': "D'acord",
        'cancel': 'Cancel·la',
        'yes': 'Sí',
        'no': 'No',
        'tied': 'El marcador està empatat. No es pot registrar cap guanyador.',
        'confirm': "Registrar {winner} com a guanyador del set {game}?\nMarcador: {score}\nS'afegeix un set al guanyador, es reinicien els punts i comença el set següent.",
        'invalid': 'Introduïu un títol, un número de set positiu i nombres enters no negatius de sets guanyats.',
        'display_settings': 'Configuració de pantalla',
        'display_error': 'Comproveu la configuració de pantalla de Windows.',
        'direction': "Esquerra i dreta es refereixen a la pantalla de l'àrbitre.",
        'single': 'Mode de pantalla única',
        'help': "Connecteu un portàtil a un monitor extern o televisor i seleccioneu Amplia al Windows.\nEls resultats de l'àrbitre i del públic es mostren invertits i sincronitzats en temps real.",
        'shortcuts': 'Dreceres de teclat',
        'developer': 'Desenvolupat per Whisker',
        'email': 'Correu electrònic',
        'free': 'Aquest programari és gratuït.',
        'rights': 'Tots els drets reservats.',
        'default_left': 'Barcelona',
        'default_right': 'Girona',
        'default_title': 'Competició entre escoles'},
 'sq': {       'control': 'Kontrolli i gjyqtarit',
        'audience': 'Ekrani i publikut',
        'left_plus': 'Majtas +1',
        'left_minus': 'Majtas -1',
        'swap': 'Ndërro anët',
        'reset': 'Zero pikët',
        'edit_names': 'Ndrysho ekipet',
        'fullscreen': 'Ekran i plotë',
        'right_minus': 'Djathtas -1',
        'right_plus': 'Djathtas +1',
        'start': 'Nis kohëmatësin',
        'pause': 'Ndalo përkohësisht',
        'reset_clock': 'Rivendos kohëmatësin',
        'record': 'Regjistro setin',
        'settings': 'Cilësimet e ndeshjes',
        'instructions': 'Udhëzime',
        'language': 'Gjuha',
        'about': 'Rreth programit',
        'left_name': 'Emri i ekipit majtas',
        'right_name': 'Emri i ekipit djathtas',
        'match_title': 'Titulli i ndeshjes',
        'current_game': 'Seti aktual',
        'wins': 'Setet e fituara',
        'game': 'Seti {game}',
        'ok': 'Në rregull',
        'cancel': 'Anulo',
        'yes': 'Po',
        'no': 'Jo',
        'tied': 'Pikët janë të barabarta. Nuk mund të regjistrohet fitues.',
        'confirm': 'Të regjistrohet {winner} si fitues i setit {game}?\nPikët: {score}\nFituesit i shtohet një set, pikët zerojnë dhe nis seti tjetër.',
        'invalid': 'Shkruani titullin, numrin pozitiv të setit dhe numrat e plotë jonegativë të seteve të fituara.',
        'display_settings': 'Cilësimet e ekranit',
        'display_error': 'Kontrolloni cilësimet e ekranit në Windows.',
        'direction': 'Majtas dhe djathtas i referohen ekranit të gjyqtarit.',
        'single': 'Modaliteti me një ekran',
        'help': 'Lidhni laptopin me monitor ose TV të jashtëm dhe zgjidhni Extend në Windows.\nPikët në ekranet e gjyqtarit dhe publikut shfaqen anasjelltas dhe sinkronizohen në kohë reale.',
        'shortcuts': 'Shkurtore të tastierës',
        'developer': 'Zhvilluar nga Whisker',
        'email': 'Email',
        'free': 'Ky program ofrohet falas.',
        'rights': 'Të gjitha të drejtat e rezervuara.',
        'default_left': 'Tiranë',
        'default_right': 'Durrës',
        'default_title': 'Garë ndërmjet shkollave'},
 'sl': {       'control': 'Sodniško upravljanje',
        'audience': 'Zaslon za gledalce',
        'left_plus': 'Levo +1',
        'left_minus': 'Levo -1',
        'swap': 'Zamenjaj strani',
        'reset': 'Ponastavi točke',
        'edit_names': 'Uredi ekipi',
        'fullscreen': 'Celozaslonsko',
        'right_minus': 'Desno -1',
        'right_plus': 'Desno +1',
        'start': 'Zaženi časovnik',
        'pause': 'Začasno ustavi časovnik',
        'reset_clock': 'Ponastavi časovnik',
        'record': 'Zabeleži niz',
        'settings': 'Nastavitve tekme',
        'instructions': 'Navodila',
        'language': 'Jezik',
        'about': 'O programu',
        'left_name': 'Ime leve ekipe',
        'right_name': 'Ime desne ekipe',
        'match_title': 'Naslov tekme',
        'current_game': 'Trenutni niz',
        'wins': 'Dobljeni nizi',
        'game': 'Niz {game}',
        'ok': 'V redu',
        'cancel': 'Prekliči',
        'yes': 'Da',
        'no': 'Ne',
        'tied': 'Izid je izenačen. Zmagovalca ni mogoče zabeležiti.',
        'confirm': 'Zabeležim {winner} kot zmagovalca niza {game}?\nIzid: {score}\nZmagovalec dobi niz, točke se ponastavijo in začne se naslednji niz.',
        'invalid': 'Vnesite naslov, pozitivno številko niza in nenegativna cela števila dobljenih nizov.',
        'display_settings': 'Nastavitve zaslona',
        'display_error': 'Preverite nastavitve zaslona Windows.',
        'direction': 'Levo in desno se nanašata na sodniški zaslon.',
        'single': 'En zaslon',
        'help': 'Prenosnik priključite na zunanji zaslon ali TV in v Windows izberite Razširi.\nRezultati za sodnika in gledalce so obrnjeni in sinhronizirani v realnem času.',
        'shortcuts': 'Bližnjice na tipkovnici',
        'developer': 'Razvil Whisker',
        'email': 'E-pošta',
        'free': 'Programska oprema je brezplačna.',
        'rights': 'Vse pravice pridržane.',
        'default_left': 'Ljubljana',
        'default_right': 'Maribor',
        'default_title': 'Medšolsko tekmovanje'},
 'mk': {       'control': 'Судиска контрола',
        'audience': 'Екран за публика',
        'left_plus': 'Лево +1',
        'left_minus': 'Лево -1',
        'swap': 'Смени страни',
        'reset': 'Нулирај поени',
        'edit_names': 'Уреди тимови',
        'fullscreen': 'Цел екран',
        'right_minus': 'Десно -1',
        'right_plus': 'Десно +1',
        'start': 'Стартувај тајмер',
        'pause': 'Паузирај тајмер',
        'reset_clock': 'Нулирај тајмер',
        'record': 'Запиши сет',
        'settings': 'Поставки за натпревар',
        'instructions': 'Упатства',
        'language': 'Јазик',
        'about': 'За програмата',
        'left_name': 'Име на левиот тим',
        'right_name': 'Име на десниот тим',
        'match_title': 'Назив на натпревар',
        'current_game': 'Тековен сет',
        'wins': 'Освоени сетови',
        'game': 'Сет {game}',
        'ok': 'Во ред',
        'cancel': 'Откажи',
        'yes': 'Да',
        'no': 'Не',
        'tied': 'Резултатот е изедначен. Не може да се запише победник.',
        'confirm': 'Да се запише {winner} како победник на сет {game}?\nРезултат: {score}\nПобедникот добива еден сет, поените се нулираат и почнува следниот сет.',
        'invalid': 'Внесете назив, позитивен број на сет и ненегативни цели броеви на освоени сетови.',
        'display_settings': 'Поставки за екран',
        'display_error': 'Проверете ги поставките за екран во Windows.',
        'direction': 'Лево и десно се однесуваат на екранот на судијата.',
        'single': 'Режим со еден екран',
        'help': 'Поврзете лаптоп со надворешен монитор или телевизор и изберете Extend во Windows.\nРезултатите за судијата и публиката се обратни и синхронизирани во реално време.',
        'shortcuts': 'Кратенки на тастатура',
        'developer': 'Развиено од Whisker',
        'email': 'Е-пошта',
        'free': 'Софтверот е бесплатен.',
        'rights': 'Сите права се задржани.',
        'default_left': 'Скопје',
        'default_right': 'Битола',
        'default_title': 'Меѓуучилишен натпревар'},
 'tr': {       'control': 'Hakem kontrolü',
        'audience': 'Seyirci ekranı',
        'left_plus': 'Sol +1',
        'left_minus': 'Sol -1',
        'swap': 'Taraf değiştir',
        'reset': 'Skoru sıfırla',
        'edit_names': 'Takımları düzenle',
        'fullscreen': 'Tam ekran',
        'right_minus': 'Sağ -1',
        'right_plus': 'Sağ +1',
        'start': 'Süreyi başlat',
        'pause': 'Süreyi duraklat',
        'reset_clock': 'Süreyi sıfırla',
        'record': 'Seti kaydet',
        'settings': 'Maç ayarları',
        'instructions': 'Kullanım kılavuzu',
        'language': 'Dil',
        'about': 'Hakkında',
        'left_name': 'Sol takım adı',
        'right_name': 'Sağ takım adı',
        'match_title': 'Maç adı',
        'current_game': 'Geçerli set',
        'wins': 'Kazanılan setler',
        'game': 'Set {game}',
        'ok': 'Tamam',
        'cancel': 'İptal',
        'yes': 'Evet',
        'no': 'Hayır',
        'tied': 'Skor eşit. Kazanan kaydedilemez.',
        'confirm': '{winner}, {game}. setin galibi olarak kaydedilsin mi?\nSkor: {score}\nKazanan bir set alır, skor sıfırlanır ve sonraki set başlar.',
        'invalid': 'Bir maç adı, pozitif set numarası ve negatif olmayan tam sayı set galibiyetleri girin.',
        'display_settings': 'Ekran ayarları',
        'display_error': 'Windows ekran ayarlarını kontrol edin.',
        'direction': 'Sol ve sağ, hakem ekranına göredir.',
        'single': 'Tek ekran modu',
        'help': "Dizüstü bilgisayarı harici monitöre veya TV'ye bağlayıp Windows ekran ayarlarında Genişlet'i seçin.\nHakem ve seyirci skorları ters sırada ve anlık eşzamanlı görünür.",
        'shortcuts': 'Klavye kısayolları',
        'developer': 'Whisker tarafından geliştirildi',
        'email': 'E-posta',
        'free': 'Bu yazılım ücretsizdir.',
        'rights': 'Tüm hakları saklıdır.',
        'default_left': 'İstanbul',
        'default_right': 'Ankara',
        'default_title': 'Okullar Arası Yarışma'},
 'fa': {       'control': 'کنترل داور',
        'audience': 'نمایش تماشاگران',
        'left_plus': 'چپ +1',
        'left_minus': 'چپ -1',
        'swap': 'جابه\u200cجایی طرف\u200cها',
        'reset': 'صفر کردن امتیاز',
        'edit_names': 'ویرایش تیم\u200cها',
        'fullscreen': 'تمام صفحه',
        'right_minus': 'راست -1',
        'right_plus': 'راست +1',
        'start': 'شروع زمان\u200cسنج',
        'pause': 'مکث زمان\u200cسنج',
        'reset_clock': 'بازنشانی زمان\u200cسنج',
        'record': 'ثبت ست',
        'settings': 'تنظیمات مسابقه',
        'instructions': 'راهنما',
        'language': 'زبان',
        'about': 'درباره',
        'left_name': 'نام تیم چپ',
        'right_name': 'نام تیم راست',
        'match_title': 'عنوان مسابقه',
        'current_game': 'ست جاری',
        'wins': 'ست\u200cهای برده',
        'game': 'ست {game}',
        'ok': 'تأیید',
        'cancel': 'لغو',
        'yes': 'بله',
        'no': 'خیر',
        'tied': 'امتیازها برابر است. نمی\u200cتوان برنده\u200cای ثبت کرد.',
        'confirm': '{winner} به عنوان برنده ست {game} ثبت شود؟\nامتیاز: {score}\nیک برد به تیم برنده افزوده می\u200cشود، امتیازها صفر و ست بعدی آغاز می\u200cشود.',
        'invalid': 'عنوان مسابقه، شماره ست مثبت و تعداد صحیح نامنفی بردها را وارد کنید.',
        'display_settings': 'تنظیمات نمایشگر',
        'display_error': 'تنظیمات نمایشگر ویندوز را بررسی کنید.',
        'direction': 'چپ و راست بر اساس صفحه داور است.',
        'single': 'حالت تک\u200cنمایشگر',
        'help': 'لپ\u200cتاپ را به نمایشگر خارجی یا تلویزیون وصل کنید و در تنظیمات ویندوز Extend را انتخاب کنید.\nامتیازها در صفحه داور و تماشاگران با ترتیب معکوس و همزمان نمایش داده می\u200cشوند.',
        'shortcuts': 'میانبرهای صفحه\u200cکلید',
        'developer': 'توسعه\u200cیافته توسط Whisker',
        'email': 'ایمیل',
        'free': 'این نرم\u200cافزار رایگان است.',
        'rights': 'تمام حقوق محفوظ است.',
        'default_left': 'تهران',
        'default_right': 'اصفهان',
        'default_title': 'مسابقه بین مدارس'},
 'uz': {       'control': 'Hakam boshqaruvi',
        'audience': 'Tomoshabinlar ekrani',
        'left_plus': 'Chap +1',
        'left_minus': 'Chap -1',
        'swap': 'Tomonlarni almashtirish',
        'reset': 'Hisobni nollash',
        'edit_names': 'Jamoalarni tahrirlash',
        'fullscreen': 'Toʻliq ekran',
        'right_minus': 'Oʻng -1',
        'right_plus': 'Oʻng +1',
        'start': 'Vaqtni boshlash',
        'pause': 'Vaqtni pauza qilish',
        'reset_clock': 'Vaqtni nollash',
        'record': 'Setni qayd etish',
        'settings': 'Uchrashuv sozlamalari',
        'instructions': 'Yoʻriqnoma',
        'language': 'Til',
        'about': 'Dastur haqida',
        'left_name': 'Chap jamoa nomi',
        'right_name': 'Oʻng jamoa nomi',
        'match_title': 'Uchrashuv nomi',
        'current_game': 'Joriy set',
        'wins': 'Yutilgan setlar',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Bekor qilish',
        'yes': 'Ha',
        'no': 'Yoʻq',
        'tied': 'Hisob teng. Gʻolibni qayd qilib boʻlmaydi.',
        'confirm': '{winner} jamoasi {game}-set gʻolibi sifatida qayd etilsinmi?\nHisob: {score}\nGʻolibga bitta set qoʻshiladi, hisob nollanadi va keyingi set boshlanadi.',
        'invalid': 'Nom, musbat set raqami va manfiy boʻlmagan butun gʻalaba sonlarini kiriting.',
        'display_settings': 'Ekran sozlamalari',
        'display_error': 'Windows ekran sozlamalarini tekshiring.',
        'direction': 'Chap va oʻng hakam ekraniga nisbatan.',
        'single': 'Bitta ekran rejimi',
        'help': 'Noutbukni tashqi monitor yoki televizorga ulang va Windows sozlamalarida Extend ni tanlang.\nHakam va tomoshabinlar hisobi teskari tartibda, real vaqtda sinxron koʻrsatiladi.',
        'shortcuts': 'Klaviatura yorliqlari',
        'developer': 'Whisker tomonidan ishlab chiqilgan',
        'email': 'Elektron pochta',
        'free': 'Bu dastur bepul.',
        'rights': 'Barcha huquqlar himoyalangan.',
        'default_left': 'Toshkent',
        'default_right': 'Samarqand',
        'default_title': 'Maktablararo musobaqa'},
 'ps': {       'control': 'د حکم کنټرول',
        'audience': 'د نندارچیانو پرده',
        'left_plus': 'چپ +1',
        'left_minus': 'چپ -1',
        'swap': 'اړخونه بدلول',
        'reset': 'نمرې صفر کول',
        'edit_names': 'د لوبډلو سمول',
        'fullscreen': 'بشپړه پرده',
        'right_minus': 'ښی -1',
        'right_plus': 'ښی +1',
        'start': 'وخت پیلول',
        'pause': 'وخت ځنډول',
        'reset_clock': 'وخت صفر کول',
        'record': 'سیټ ثبتول',
        'settings': 'د سیالۍ امستنې',
        'instructions': 'لارښوونې',
        'language': 'ژبه',
        'about': 'د پروګرام په اړه',
        'left_name': 'د چپې لوبډلې نوم',
        'right_name': 'د ښۍ لوبډلې نوم',
        'match_title': 'د سیالۍ نوم',
        'current_game': 'اوسنی سیټ',
        'wins': 'ګټل شوي سیټونه',
        'game': 'سیټ {game}',
        'ok': 'سمه ده',
        'cancel': 'لغوه کول',
        'yes': 'هو',
        'no': 'نه',
        'tied': 'نمرې برابرې دي. ګټونکی نشي ثبتېدای.',
        'confirm': 'ایا {winner} د {game} سیټ ګټونکی ثبت شي؟\nنمرې: {score}\nګټونکي ته یو سیټ ورزیاتېږي، نمرې صفر کېږي او بل سیټ پیلېږي.',
        'invalid': 'د سیالۍ نوم، د سیټ مثبته شمېره او د ګټلو سیټونو نامنفي صحیح شمېرې ولیکئ.',
        'display_settings': 'د پردې امستنې',
        'display_error': 'د Windows د پردې امستنې وګورئ.',
        'direction': 'چپ او ښی د حکم د پردې له مخې دي.',
        'single': 'د یوې پردې حالت',
        'help': 'لپټاپ له بهرنۍ پردې یا تلویزیون سره ونښلوئ او په Windows کې Extend وټاکئ.\nد حکم او نندارچیانو نمرې په سرچپه ترتیب او په یو وخت ښکاري.',
        'shortcuts': 'د کیبورډ لنډلارې',
        'developer': 'د Whisker له خوا جوړ شوی',
        'email': 'برېښنالیک',
        'free': 'دا سافټویر وړیا دی.',
        'rights': 'ټول حقوق خوندي دي.',
        'default_left': 'کندهار',
        'default_right': 'جلال\u200cآباد',
        'default_title': 'د ښوونځیو ترمنځ سیالي'},
 'kk': {       'control': 'Төреші басқаруы',
        'audience': 'Көрермен экраны',
        'left_plus': 'Сол +1',
        'left_minus': 'Сол -1',
        'swap': 'Тараптарды ауыстыру',
        'reset': 'Есепті нөлдеу',
        'edit_names': 'Командаларды өңдеу',
        'fullscreen': 'Толық экран',
        'right_minus': 'Оң -1',
        'right_plus': 'Оң +1',
        'start': 'Таймерді бастау',
        'pause': 'Таймерді кідірту',
        'reset_clock': 'Таймерді нөлдеу',
        'record': 'Сетті тіркеу',
        'settings': 'Матч баптаулары',
        'instructions': 'Нұсқаулық',
        'language': 'Тіл',
        'about': 'Бағдарлама туралы',
        'left_name': 'Сол команда атауы',
        'right_name': 'Оң команда атауы',
        'match_title': 'Матч атауы',
        'current_game': 'Ағымдағы сет',
        'wins': 'Ұтқан сеттер',
        'game': 'Сет {game}',
        'ok': 'Жарайды',
        'cancel': 'Бас тарту',
        'yes': 'Иә',
        'no': 'Жоқ',
        'tied': 'Есеп тең. Жеңімпазды тіркеу мүмкін емес.',
        'confirm': '{winner} командасын {game}-сет жеңімпазы ретінде тіркеу керек пе?\nЕсеп: {score}\nЖеңімпазға бір сет қосылады, есеп нөлденіп, келесі сет басталады.',
        'invalid': 'Матч атауын, оң сет нөмірін және ұтқан сеттердің теріс емес бүтін сандарын енгізіңіз.',
        'display_settings': 'Экран баптаулары',
        'display_error': 'Windows экран баптауларын тексеріңіз.',
        'direction': 'Сол және оң төреші экранына қатысты.',
        'single': 'Бір экран режимі',
        'help': 'Ноутбукті сыртқы мониторға немесе теледидарға жалғап, Windows жүйесінде Кеңейту параметрін таңдаңыз.\nТөреші мен көрермен есептері кері ретпен және нақты уақытта көрсетіледі.',
        'shortcuts': 'Пернетақта тіркесімдері',
        'developer': 'Whisker әзірлеген',
        'email': 'Электрондық пошта',
        'free': 'Бұл бағдарлама тегін.',
        'rights': 'Барлық құқықтар қорғалған.',
        'default_left': 'Алматы',
        'default_right': 'Астана',
        'default_title': 'Мектепаралық жарыс'},
 'mn': {       'control': 'Шүүгчийн удирдлага',
        'audience': 'Үзэгчийн дэлгэц',
        'left_plus': 'Зүүн +1',
        'left_minus': 'Зүүн -1',
        'swap': 'Тал солих',
        'reset': 'Оноо тэглэх',
        'edit_names': 'Баг засах',
        'fullscreen': 'Бүтэн дэлгэц',
        'right_minus': 'Баруун -1',
        'right_plus': 'Баруун +1',
        'start': 'Цаг эхлүүлэх',
        'pause': 'Цаг түр зогсоох',
        'reset_clock': 'Цаг тэглэх',
        'record': 'Үе бүртгэх',
        'settings': 'Тоглолтын тохиргоо',
        'instructions': 'Заавар',
        'language': 'Хэл',
        'about': 'Програмын тухай',
        'left_name': 'Зүүн багийн нэр',
        'right_name': 'Баруун багийн нэр',
        'match_title': 'Тоглолтын нэр',
        'current_game': 'Одоогийн үе',
        'wins': 'Хожсон үе',
        'game': 'Үе {game}',
        'ok': 'Зөвшөөрөх',
        'cancel': 'Цуцлах',
        'yes': 'Тийм',
        'no': 'Үгүй',
        'tied': 'Оноо тэнцсэн. Ялагчийг бүртгэх боломжгүй.',
        'confirm': '{winner} багийг {game}-р үеийн ялагчаар бүртгэх үү?\nОноо: {score}\nЯлагчид нэг үе нэмэгдэж, оноо тэглэгдэн дараагийн үе эхэлнэ.',
        'invalid': 'Тоглолтын нэр, эерэг үеийн дугаар болон хожсон үеийн сөрөг бус бүхэл тоо оруулна уу.',
        'display_settings': 'Дэлгэцийн тохиргоо',
        'display_error': 'Windows дэлгэцийн тохиргоог шалгана уу.',
        'direction': 'Зүүн болон баруун нь шүүгчийн дэлгэцээр тодорхойлогдоно.',
        'single': 'Нэг дэлгэцийн горим',
        'help': 'Зөөврийн компьютерыг гадаад дэлгэц эсвэл зурагттай холбоод Windows-д Extend сонгоно уу.\nШүүгч, үзэгчийн оноо урвуу байрлалаар бодит цагт синхрон харагдана.',
        'shortcuts': 'Гарын товчлол',
        'developer': 'Whisker хөгжүүлсэн',
        'email': 'Цахим шуудан',
        'free': 'Энэ програм үнэгүй.',
        'rights': 'Бүх эрх хуулиар хамгаалагдсан.',
        'default_left': 'Улаанбаатар',
        'default_right': 'Дархан',
        'default_title': 'Сургууль хоорондын тэмцээн'},
 'az': {       'control': 'Hakim idarəetməsi',
        'audience': 'Tamaşaçı ekranı',
        'left_plus': 'Sol +1',
        'left_minus': 'Sol -1',
        'swap': 'Tərəfləri dəyiş',
        'reset': 'Xalı sıfırla',
        'edit_names': 'Komandaları redaktə et',
        'fullscreen': 'Tam ekran',
        'right_minus': 'Sağ -1',
        'right_plus': 'Sağ +1',
        'start': 'Vaxtı başlat',
        'pause': 'Vaxtı dayandır',
        'reset_clock': 'Vaxtı sıfırla',
        'record': 'Seti qeyd et',
        'settings': 'Oyun parametrləri',
        'instructions': 'Təlimat',
        'language': 'Dil',
        'about': 'Haqqında',
        'left_name': 'Sol komandanın adı',
        'right_name': 'Sağ komandanın adı',
        'match_title': 'Oyun adı',
        'current_game': 'Cari set',
        'wins': 'Qazanılan setlər',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Ləğv et',
        'yes': 'Bəli',
        'no': 'Xeyr',
        'tied': 'Hesab bərabərdir. Qalib qeyd edilə bilməz.',
        'confirm': '{winner} komandası {game}-ci setin qalibi kimi qeyd edilsin?\nHesab: {score}\nQalibə bir set əlavə olunur, xal sıfırlanır və növbəti set başlayır.',
        'invalid': 'Oyun adı, müsbət set nömrəsi və mənfi olmayan tam set qələbəsi saylarını daxil edin.',
        'display_settings': 'Ekran parametrləri',
        'display_error': 'Windows ekran parametrlərini yoxlayın.',
        'direction': 'Sol və sağ hakim ekranına aiddir.',
        'single': 'Tək ekran rejimi',
        'help': 'Noutbuku xarici monitor və ya televizora qoşun, Windows-da Extend seçin.\nHakim və tamaşaçı ekranlarında xallar əks sırada və real vaxtda göstərilir.',
        'shortcuts': 'Klaviatura qısayolları',
        'developer': 'Whisker tərəfindən hazırlanıb',
        'email': 'E-poçt',
        'free': 'Bu proqram pulsuzdur.',
        'rights': 'Bütün hüquqlar qorunur.',
        'default_left': 'Bakı',
        'default_right': 'Gəncə',
        'default_title': 'Məktəblərarası yarış'},
 'ku': {       'control': 'Kontrola hakem',
        'audience': 'Ekrana temaşevanan',
        'left_plus': 'Çep +1',
        'left_minus': 'Çep -1',
        'swap': 'Aliyan biguherîne',
        'reset': 'Xalan sifir bike',
        'edit_names': 'Tîman sererast bike',
        'fullscreen': 'Ekrana tijî',
        'right_minus': 'Rast -1',
        'right_plus': 'Rast +1',
        'start': 'Demjimêrê bide destpêkirin',
        'pause': 'Demjimêrê rawestîne',
        'reset_clock': 'Demjimêrê sifir bike',
        'record': 'Setê tomar bike',
        'settings': 'Mîhengên maçê',
        'instructions': 'Rêber',
        'language': 'Ziman',
        'about': 'Derbarê bernameyê',
        'left_name': 'Navê tîma çepê',
        'right_name': 'Navê tîma rastê',
        'match_title': 'Navê maçê',
        'current_game': 'Seta heyî',
        'wins': 'Setên bidestxistî',
        'game': 'Seta {game}',
        'ok': 'Baş e',
        'cancel': 'Betal bike',
        'yes': 'Erê',
        'no': 'Na',
        'tied': 'Xal wekhev in. Serketî nayê tomarkirin.',
        'confirm': '{winner} wek serketiya seta {game} were tomarkirin?\nXal: {score}\nSetek ji serketî re tê zêdekirin, xal dibin sifir û seta din dest pê dike.',
        'invalid': 'Navê maçê, jimara pozîtîf a setê û jimarên tam ên ne negatîf ên setên bidestxistî binivîse.',
        'display_settings': 'Mîhengên ekranê',
        'display_error': 'Mîhengên ekranê yên Windowsê kontrol bike.',
        'direction': 'Çep û rast li gorî ekrana hakem in.',
        'single': 'Moda yek ekranê',
        'help': 'Laptopê bi ekranek derveyî an televîzyonê ve girê bide û di Windowsê de Extend hilbijêre.\nXalên hakem û temaşevanan berevajî û di heman demê de nîşan didin.',
        'shortcuts': 'Kurteyên klavyeyê',
        'developer': 'Ji aliyê Whisker ve hatiye çêkirin',
        'email': 'E-name',
        'free': 'Ev bername belaş e.',
        'rights': 'Hemû maf parastî ne.',
        'default_left': 'Amed',
        'default_right': 'Mêrdîn',
        'default_title': 'Pêşbaziya navbera dibistanan'},
 'prs': {       'control': 'کنترول داور',
        'audience': 'صفحه تماشاگران',
        'left_plus': 'چپ +1',
        'left_minus': 'چپ -1',
        'swap': 'تبدیل طرف\u200cها',
        'reset': 'صفر کردن نمرات',
        'edit_names': 'ویرایش تیم\u200cها',
        'fullscreen': 'تمام صفحه',
        'right_minus': 'راست -1',
        'right_plus': 'راست +1',
        'start': 'آغاز زمان\u200cسنج',
        'pause': 'توقف موقت زمان\u200cسنج',
        'reset_clock': 'صفر کردن زمان\u200cسنج',
        'record': 'ثبت ست',
        'settings': 'تنظیمات مسابقه',
        'instructions': 'رهنمود',
        'language': 'زبان',
        'about': 'درباره برنامه',
        'left_name': 'نام تیم چپ',
        'right_name': 'نام تیم راست',
        'match_title': 'عنوان مسابقه',
        'current_game': 'ست فعلی',
        'wins': 'ست\u200cهای برده',
        'game': 'ست {game}',
        'ok': 'تأیید',
        'cancel': 'لغو',
        'yes': 'بلی',
        'no': 'نخیر',
        'tied': 'نمرات مساوی است. برنده ثبت شده نمی\u200cتواند.',
        'confirm': '{winner} به عنوان برنده ست {game} ثبت شود؟\nنمرات: {score}\nیک ست به برنده افزوده می\u200cشود، نمرات صفر می\u200cشود و ست بعدی آغاز می\u200cگردد.',
        'invalid': 'عنوان مسابقه، شماره مثبت ست و تعداد صحیح نامنفی ست\u200cهای برده را وارد کنید.',
        'display_settings': 'تنظیمات صفحه نمایش',
        'display_error': 'تنظیمات صفحه نمایش Windows را بررسی کنید.',
        'direction': 'چپ و راست بر اساس صفحه داور است.',
        'single': 'حالت یک صفحه',
        'help': 'کمپیوتر لپ\u200cتاپ را به مانیتور خارجی یا تلویزیون وصل کنید و در Windows گزینه Extend را انتخاب کنید.\nنمرات داور و تماشاگران به ترتیب معکوس و همزمان نمایش داده می\u200cشود.',
        'shortcuts': 'کلیدهای میانبر',
        'developer': 'ساخته شده توسط Whisker',
        'email': 'ایمیل',
        'free': 'این نرم\u200cافزار رایگان است.',
        'rights': 'تمام حقوق محفوظ است.',
        'default_left': 'کابل',
        'default_right': 'هرات',
        'default_title': 'مسابقه بین مکاتب'},
 'ky': {       'control': 'Калыстын башкаруусу',
        'audience': 'Көрүүчүлөр экраны',
        'left_plus': 'Сол +1',
        'left_minus': 'Сол -1',
        'swap': 'Тараптарды алмаштыр',
        'reset': 'Упайды нөлдө',
        'edit_names': 'Командаларды түзөт',
        'fullscreen': 'Толук экран',
        'right_minus': 'Оң -1',
        'right_plus': 'Оң +1',
        'start': 'Таймерди башта',
        'pause': 'Таймерди убактылуу токтот',
        'reset_clock': 'Таймерди нөлдө',
        'record': 'Сетти катта',
        'settings': 'Мелдеш жөндөөлөрү',
        'instructions': 'Нускама',
        'language': 'Тил',
        'about': 'Программа жөнүндө',
        'left_name': 'Сол команданын аты',
        'right_name': 'Оң команданын аты',
        'match_title': 'Мелдештин аты',
        'current_game': 'Учурдагы сет',
        'wins': 'Уткан сеттер',
        'game': 'Сет {game}',
        'ok': 'Макул',
        'cancel': 'Жокко чыгар',
        'yes': 'Ооба',
        'no': 'Жок',
        'tied': 'Упайлар тең. Жеңүүчүнү каттоо мүмкүн эмес.',
        'confirm': '{winner} командасын {game}-сеттин жеңүүчүсү катары каттайбызбы?\nУпай: {score}\nЖеңүүчүгө бир сет кошулат, упайлар нөлдөнүп кийинки сет башталат.',
        'invalid': 'Мелдештин атын, оң сет номерин жана уткан сеттердин терс эмес бүтүн сандарын кириңиз.',
        'display_settings': 'Экран жөндөөлөрү',
        'display_error': 'Windows экран жөндөөлөрүн текшериңиз.',
        'direction': 'Сол жана оң калыстын экранына жараша.',
        'single': 'Бир экран режими',
        'help': 'Ноутбукту тышкы мониторго же сыналгыга туташтырып, Windows ичинде Extend тандаңыз.\nКалыс менен көрүүчүлөрдүн упайлары тескери тартипте жана реалдуу убакытта көрсөтүлөт.',
        'shortcuts': 'Ыкчам баскычтар',
        'developer': 'Whisker иштеп чыккан',
        'email': 'Электрондук почта',
        'free': 'Бул программа акысыз.',
        'rights': 'Бардык укуктар корголгон.',
        'default_left': 'Бишкек',
        'default_right': 'Ош',
        'default_title': 'Мектептер аралык мелдеш'},
 'tg': {       'control': 'Идоракунии довар',
        'audience': 'Экрани тамошобинон',
        'left_plus': 'Чап +1',
        'left_minus': 'Чап -1',
        'swap': 'Иваз кардани тарафҳо',
        'reset': 'Холҳоро сифр кардан',
        'edit_names': 'Таҳрири дастаҳо',
        'fullscreen': 'Экрани пурра',
        'right_minus': 'Рост -1',
        'right_plus': 'Рост +1',
        'start': 'Оғози вақтсанҷ',
        'pause': 'Таваққуфи вақтсанҷ',
        'reset_clock': 'Аз нав танзим кардани вақтсанҷ',
        'record': 'Сабти сет',
        'settings': 'Танзимоти мусобиқа',
        'instructions': 'Дастур',
        'language': 'Забон',
        'about': 'Дар бораи барнома',
        'left_name': 'Номи дастаи чап',
        'right_name': 'Номи дастаи рост',
        'match_title': 'Номи мусобиқа',
        'current_game': 'Сети ҷорӣ',
        'wins': 'Сетҳои бурда',
        'game': 'Сет {game}',
        'ok': 'Хуб',
        'cancel': 'Бекор кардан',
        'yes': 'Ҳа',
        'no': 'Не',
        'tied': 'Холҳо баробаранд. Ғолибро сабт кардан мумкин нест.',
        'confirm': '{winner} ҳамчун ғолиби сети {game} сабт шавад?\nХолҳо: {score}\nБа ғолиб як сет илова мешавад, холҳо сифр мешаванд ва сети нав оғоз меёбад.',
        'invalid': 'Ном, рақами мусбати сет ва ададҳои бутуни ғайриманфии сетҳои бурдаро ворид кунед.',
        'display_settings': 'Танзимоти экран',
        'display_error': 'Танзимоти экрани Windows-ро санҷед.',
        'direction': 'Чап ва рост нисбат ба экрани довар мебошанд.',
        'single': 'Ҳолати як экран',
        'help': 'Ноутбукро ба монитор ё телевизори беруна пайваст кунед ва дар Windows Extend-ро интихоб кунед.\nХолҳои довар ва тамошобинон ба тартиби баръакс ва ҳамзамон намоиш дода мешаванд.',
        'shortcuts': 'Миёнбурҳои клавиатура',
        'developer': 'Аз ҷониби Whisker таҳия шудааст',
        'email': 'Почтаи электронӣ',
        'free': 'Ин барнома ройгон аст.',
        'rights': 'Ҳамаи ҳуқуқҳо ҳифз шудаанд.',
        'default_left': 'Душанбе',
        'default_right': 'Хуҷанд',
        'default_title': 'Мусобиқаи байнимактабӣ'},
 'tk': {       'control': 'Emin dolandyryşy',
        'audience': 'Tomaşaçy ekrany',
        'left_plus': 'Çep +1',
        'left_minus': 'Çep -1',
        'swap': 'Taraplary çalyş',
        'reset': 'Utuklary nolla',
        'edit_names': 'Toparlary üýtget',
        'fullscreen': 'Doly ekran',
        'right_minus': 'Sag -1',
        'right_plus': 'Sag +1',
        'start': 'Wagty başlat',
        'pause': 'Wagty sägindir',
        'reset_clock': 'Wagty nolla',
        'record': 'Seti ýazga al',
        'settings': 'Ýaryş sazlamalary',
        'instructions': 'Gollanma',
        'language': 'Dil',
        'about': 'Programma barada',
        'left_name': 'Çep toparyň ady',
        'right_name': 'Sag toparyň ady',
        'match_title': 'Ýaryşyň ady',
        'current_game': 'Häzirki set',
        'wins': 'Ýeňiş gazanylan setler',
        'game': 'Set {game}',
        'ok': 'Bolýar',
        'cancel': 'Ýatyr',
        'yes': 'Hawa',
        'no': 'Ýok',
        'tied': 'Hasap deň. Ýeňijini ýazga almak bolmaýar.',
        'confirm': '{winner} topary {game}-nji setiň ýeňijisi hökmünde ýazga alynmalymy?\nHasap: {score}\nÝeňijä bir set goşulýar, utuklar nollanýar we indiki set başlanýar.',
        'invalid': 'Ýaryşyň adyny, položitel set belgisini we ýeňiş gazanylan setleriň otrisatel däl bitin sanlaryny '
                   'giriziň.',
        'display_settings': 'Ekran sazlamalary',
        'display_error': 'Windows ekran sazlamalaryny barlaň.',
        'direction': 'Çep we sag eminiň ekrany boýunça kesgitlenýär.',
        'single': 'Bir ekran düzgüni',
        'help': 'Noutbugy daşarky monitora ýa-da telewizora birikdiriň we Windows-da Extend saýlaň.\nEmin we tomaşaçy ekranlarynda hasap ters tertipde we şol bir wagtda görkezilýär.',
        'shortcuts': 'Klawiatura gysga ýollary',
        'developer': 'Whisker tarapyndan işlenip düzüldi',
        'email': 'E-poçta',
        'free': 'Bu programma mugt.',
        'rights': 'Ähli hukuklar goralan.',
        'default_left': 'Aşgabat',
        'default_right': 'Mary',
        'default_title': 'Mekdepleriň arasyndaky ýaryş'},
 'pt-BR': {       'control': 'Controle do árbitro',
        'audience': 'Tela do público',
        'left_plus': 'Esquerda +1',
        'left_minus': 'Esquerda -1',
        'swap': 'Trocar lados',
        'reset': 'Zerar placar',
        'edit_names': 'Editar equipes',
        'fullscreen': 'Tela cheia',
        'right_minus': 'Direita -1',
        'right_plus': 'Direita +1',
        'start': 'Iniciar cronômetro',
        'pause': 'Pausar cronômetro',
        'reset_clock': 'Zerar cronômetro',
        'record': 'Registrar set',
        'settings': 'Configurações da partida',
        'instructions': 'Instruções',
        'language': 'Idioma',
        'about': 'Sobre',
        'left_name': 'Nome da equipe à esquerda',
        'right_name': 'Nome da equipe à direita',
        'match_title': 'Nome da partida',
        'current_game': 'Set atual',
        'wins': 'Sets vencidos',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Cancelar',
        'yes': 'Sim',
        'no': 'Não',
        'tied': 'O placar está empatado. Não é possível registrar um vencedor.',
        'confirm': 'Registrar {winner} como vencedor do set {game}?\nPlacar: {score}\nO vencedor ganha um set, o placar é zerado e o próximo set começa.',
        'invalid': 'Informe o título, um número de set positivo e quantidades inteiras não negativas de sets vencidos.',
        'display_settings': 'Configurações de tela',
        'display_error': 'Verifique as configurações de tela do Windows.',
        'direction': 'Esquerda e direita referem-se à tela do árbitro.',
        'single': 'Modo de tela única',
        'help': 'Conecte o notebook a um monitor externo ou TV e selecione Estender nas configurações do Windows.\nOs placares do árbitro e do público aparecem invertidos e sincronizados em tempo real.',
        'shortcuts': 'Atalhos de teclado',
        'developer': 'Desenvolvido por Whisker',
        'email': 'E-mail',
        'free': 'Este software é gratuito.',
        'rights': 'Todos os direitos reservados.',
        'default_left': 'São Paulo',
        'default_right': 'Rio de Janeiro',
        'default_title': 'Competição interescolar'},
 'qu': {       'control': 'Taripaq kamachiy',
        'audience': 'Qhawaqkunapa pantalla',
        'left_plus': "Lluq'i +1",
        'left_minus': "Lluq'i -1",
        'swap': "K'itiy",
        'reset': "Yupayta ch'usaqman churay",
        'edit_names': 'Huñukunata allichay',
        'fullscreen': "Hunt'a pantalla",
        'right_minus': 'Paña -1',
        'right_plus': 'Paña +1',
        'start': 'Pachata qallariy',
        'pause': 'Pachata samachiy',
        'reset_clock': "Pachata ch'usaqman churay",
        'record': 'Pukllayta qillqay',
        'settings': 'Pukllaypa kamachiykuna',
        'instructions': 'Yachachiy',
        'language': 'Simi',
        'about': 'Kay programamanta',
        'left_name': "Lluq'i huñupa sutin",
        'right_name': 'Paña huñupa sutin',
        'match_title': 'Pukllaypa sutin',
        'current_game': 'Kunan pukllay',
        'wins': 'Atipasqa pukllaykuna',
        'game': 'Pukllay {game}',
        'ok': 'Allin',
        'cancel': 'Chinkachiy',
        'yes': 'Arí',
        'no': 'Mana',
        'tied': 'Yupaykuna kikinmi. Atipaqta mana qillqay atikun.',
        'confirm': "{winner} huñuta {game} pukllaypa atipaqnin hina qillqanchikchu?\nYupay: {score}\nHuk atipasqa pukllay yapakun, yupaykuna ch'usaqman kutin, qatiq pukllay qallarin.",
        'invalid': "Pukllaypa sutinta, hukmanta aswan hatun yupayninta, atipasqa pukllaykunapa mana minus kaq hunt'a "
                   'yupayninkunata qillqay.',
        'display_settings': 'Pantallapa kamachiykuna',
        'display_error': 'Windows pantallapa kamachiykunata qhaway.',
        'direction': "Lluq'i, paña taripaqpa pantallanman hina.",
        'single': 'Huk pantalla',
        'help': 'Laptopta hawa pantallaman utaq TV-man tinkichiy, Windows nisqapi Extend akllay.\nTaripaqpa qhawaqkunapa yupayninkuna tikrasqa, kikin pachapi rikuchikun.',
        'shortcuts': 'Tecladopa ñankuna',
        'developer': 'Whisker ruwasqa',
        'email': 'Correo electrónico',
        'free': 'Kay programa mana qullqiyuqmi.',
        'rights': 'Llapan hayñikuna waqaychasqa.',
        'default_left': 'Qusqu',
        'default_right': 'Sicuani',
        'default_title': 'Yachaywasikunapura pukllay'},
 'gn': {       'control': "Hu'ãhára rembiapo",
        'audience': 'Ohechávape g̃uarã pantalla',
        'left_plus': 'Asu +1',
        'left_minus': 'Asu -1',
        'swap': 'Embojere lado',
        'reset': 'Emoĩ cero umi punto',
        'edit_names': 'Emyatyrõ atykuéra',
        'fullscreen': 'Pantalla tuichakue',
        'right_minus': 'Akatúa -1',
        'right_plus': 'Akatúa +1',
        'start': 'Emoñepyrũ aravo',
        'pause': "Emombyta sapy'a aravo",
        'reset_clock': 'Emoĩ cero aravo',
        'record': 'Emboguapy ñembosarái',
        'settings': 'Ñembosarái ñemboheko',
        'instructions': "Mba'éichapa ojeporu",
        'language': "Ñe'ẽ",
        'about': 'Ko programa rehegua',
        'left_name': 'Aty asu réra',
        'right_name': 'Aty akatúa réra',
        'match_title': 'Ñembosarái réra',
        'current_game': "Ñembosarái ko'ag̃agua",
        'wins': 'Ñembosarái oñeganáva',
        'game': 'Ñembosarái {game}',
        'ok': 'Oĩma',
        'cancel': 'Eheja rei',
        'yes': 'Hẽe',
        'no': 'Nahániri',
        'tied': "Punto joja. Ndaikatúi oñemboguapy pe ipu'akáva.",
        'confirm': "Oñemboguapýta {winner} pe ñembosarái {game} ipu'akávamo?\nPunto: {score}\nOñembojoapy peteĩ victoria, punto oho cero-pe ha oñepyrũ ambue ñembosarái.",
        'invalid': "Emoinge téra, papapy positivo ha papapy entero ndaha'éiva negativo umi victoria rehegua.",
        'display_settings': 'Pantalla ñemboheko',
        'display_error': 'Ehecha Windows pantalla ñemboheko.',
        'direction': "Asu ha akatúa he'ise hu'ãhára pantalla-pe.",
        'single': 'Peteĩ pantalla',
        'help': "Embojoaju laptop monitor térã TV rehe ha eiporavo Extend Windows-pe.\nPunto hu'ãhára ha ohecháva pantalla-pe ojere ha oñembojoja upe aravoitépe.",
        'shortcuts': 'Teclado rape mbyky',
        'developer': 'Whisker ojapo',
        'email': 'Correo electrónico',
        'free': 'Ko software ojeporu gratis.',
        'rights': 'Opa derecho oñeñongatu.',
        'default_left': 'Asunción',
        'default_right': 'Luque',
        'default_title': "Ñembosarái mbo'ehaokuéra apytépe"},
 'ay': {       'control': 'Taripirina apnaqawi',
        'audience': "Uñch'ukirinakana pantalla",
        'left_plus': "Ch'iqa +1",
        'left_minus': "Ch'iqa -1",
        'swap': "T'aqa mayjt'ayaña",
        'reset': 'Puntos cero ukar uchaña',
        'edit_names': 'Tamanaka askichaña',
        'fullscreen': 'Phuqhat pantalla',
        'right_minus': 'Kupi -1',
        'right_plus': 'Kupi +1',
        'start': 'Pacha qalltaña',
        'pause': "Pach samart'ayaña",
        'reset_clock': 'Pacha cero ukar uchaña',
        'record': 'Anatawi qillqaña',
        'settings': 'Anatawi wakichawi',
        'instructions': 'Yatichawi',
        'language': 'Aru',
        'about': 'Programa tuqita',
        'left_name': "Ch'iqa tamana sutipa",
        'right_name': 'Kupi tamana sutipa',
        'match_title': 'Anatawina sutipa',
        'current_game': 'Jichha anatawi',
        'wins': 'Atipata anatawinaka',
        'game': 'Anatawi {game}',
        'ok': 'Waliki',
        'cancel': 'Jan luraña',
        'yes': 'Jisa',
        'no': 'Janiwa',
        'tied': 'Puntos kikpakiwa. Atipirirux janiw qillqañjamäkiti.',
        'confirm': "{winner} tamax {game} anatawin atipiripjam qillqataspati?\nPuntos: {score}\nMä atipaw yapxatasi, puntos cero ukar kutt'i, jutir anataw qallti.",
        'invalid': "Anatawi suti, positivo anatawi jakhüwi, jan negativo enteros atipata jakhüwinak qillqt'aña.",
        'display_settings': 'Pantalla wakichawi',
        'display_error': 'Windows pantalla wakichawinak uñakipaña.',
        'direction': "Ch'iqa kupi taripirina pantallaparjamawa.",
        'single': 'Mä pantalla',
        'help': "Laptop uk anqa monitor jan ukax TV ukar chikt'ayaña, Windows ukan Extend ajlliña.\nTaripiri ukat uñch'ukirinakana puntos tikrata ukhamarak pachpankiwa.",
        'shortcuts': "Teclado jisk'a thakhinaka",
        'developer': 'Whisker lurata',
        'email': 'Correo electrónico',
        'free': 'Aka programa inakiwa.',
        'rights': 'Taqi derechos imata.',
        'default_left': 'El Alto',
        'default_right': 'La Paz',
        'default_title': 'Yatiqañ utanak taypin anatawi'},
 'sw': {       'control': 'Udhibiti wa mwamuzi',
        'audience': 'Skrini ya watazamaji',
        'left_plus': 'Kushoto +1',
        'left_minus': 'Kushoto -1',
        'swap': 'Badilisha pande',
        'reset': 'Weka alama sifuri',
        'edit_names': 'Hariri timu',
        'fullscreen': 'Skrini nzima',
        'right_minus': 'Kulia -1',
        'right_plus': 'Kulia +1',
        'start': 'Anzisha kipima muda',
        'pause': 'Sitisha kipima muda',
        'reset_clock': 'Weka muda sifuri',
        'record': 'Rekodi seti',
        'settings': 'Mipangilio ya mechi',
        'instructions': 'Maelekezo',
        'language': 'Lugha',
        'about': 'Kuhusu',
        'left_name': 'Jina la timu ya kushoto',
        'right_name': 'Jina la timu ya kulia',
        'match_title': 'Jina la mechi',
        'current_game': 'Seti ya sasa',
        'wins': 'Seti zilizopatikana kwa ushindi',
        'game': 'Seti {game}',
        'ok': 'Sawa',
        'cancel': 'Ghairi',
        'yes': 'Ndiyo',
        'no': 'Hapana',
        'tied': 'Alama ni sawa. Mshindi hawezi kurekodiwa.',
        'confirm': 'Je, {winner} arekodiwe kama mshindi wa seti {game}?\nAlama: {score}\nMshindi anaongezewa seti moja, alama zinawekwa sifuri na seti inayofuata inaanza.',
        'invalid': 'Weka jina la mechi, namba chanya ya seti na idadi kamili zisizo hasi za seti zilizopatikana kwa '
                   'ushindi.',
        'display_settings': 'Mipangilio ya skrini',
        'display_error': 'Angalia mipangilio ya skrini ya Windows.',
        'direction': 'Kushoto na kulia vinahusu skrini ya mwamuzi.',
        'single': 'Hali ya skrini moja',
        'help': 'Unganisha kompyuta mpakato na skrini ya nje au TV na uchague Extend katika Windows.\nAlama za mwamuzi na watazamaji huonyeshwa kwa mpangilio wa kinyume na kusawazishwa papo hapo.',
        'shortcuts': 'Njia za mkato za kibodi',
        'developer': 'Imetengenezwa na Whisker',
        'email': 'Barua pepe',
        'free': 'Programu hii ni bure.',
        'rights': 'Haki zote zimehifadhiwa.',
        'default_left': 'Dar es Salaam',
        'default_right': 'Nairobi',
        'default_title': 'Mashindano baina ya shule'},
 'ha': {       'control': 'Sarrafa alkalin wasa',
        'audience': 'Allon masu kallo',
        'left_plus': 'Hagu +1',
        'left_minus': 'Hagu -1',
        'swap': 'Musanya ɓangarori',
        'reset': 'Mayar da maki sifili',
        'edit_names': 'Gyara ƙungiyoyi',
        'fullscreen': 'Cikakken allo',
        'right_minus': 'Dama -1',
        'right_plus': 'Dama +1',
        'start': 'Fara agogo',
        'pause': 'Dakata da agogo',
        'reset_clock': 'Sake saita agogo',
        'record': 'Yi rikodin set',
        'settings': 'Saitunan wasa',
        'instructions': 'Umarni',
        'language': 'Harshe',
        'about': 'Game da manhaja',
        'left_name': 'Sunan ƙungiyar hagu',
        'right_name': 'Sunan ƙungiyar dama',
        'match_title': 'Sunan wasa',
        'current_game': 'Set na yanzu',
        'wins': 'Set da aka ci',
        'game': 'Set {game}',
        'ok': 'To',
        'cancel': 'Soke',
        'yes': 'Eh',
        'no': "A'a",
        'tied': 'Maki sun yi kunnen doki. Ba za a iya rubuta mai nasara ba.',
        'confirm': 'A rubuta {winner} a matsayin mai nasarar set {game}?\nMaki: {score}\nZa a ƙara set ɗaya ga mai nasara, a mayar da maki sifili, a fara set na gaba.',
        'invalid': 'Shigar da suna, lambar set mai kyau da cikakkun lambobin set da aka ci waɗanda ba su da ƙasa da sifili.',
        'display_settings': 'Saitunan allo',
        'display_error': 'Duba saitunan allo na Windows.',
        'direction': 'Hagu da dama bisa allon alkalin wasa ne.',
        'single': 'Yanayin allo ɗaya',
        'help': 'Haɗa kwamfutar tafi-da-gidanka zuwa allo na waje ko TV, zaɓi Extend a Windows.\nMakin alkalin wasa da masu kallo suna bayyana a jere akasin juna kuma suna daidaituwa nan take.',
        'shortcuts': 'Gajerun hanyoyin madannai',
        'developer': 'Whisker ne ya ƙirƙira',
        'email': 'Imel',
        'free': 'Wannan manhaja kyauta ce.',
        'rights': 'An kiyaye duk haƙƙoƙi.',
        'default_left': 'Kano',
        'default_right': 'Katsina',
        'default_title': 'Gasar makarantu'},
 'am': {       'control': 'የዳኛ መቆጣጠሪያ',
        'audience': 'የተመልካቾች ማሳያ',
        'left_plus': 'ግራ +1',
        'left_minus': 'ግራ -1',
        'swap': 'ጎን ቀይር',
        'reset': 'ነጥብ ዜሮ አድርግ',
        'edit_names': 'ቡድኖችን አርትዕ',
        'fullscreen': 'ሙሉ ማያ',
        'right_minus': 'ቀኝ -1',
        'right_plus': 'ቀኝ +1',
        'start': 'ጊዜ ጀምር',
        'pause': 'ጊዜ ለጊዜው አቁም',
        'reset_clock': 'ጊዜ ዳግም አስጀምር',
        'record': 'ዙር መዝግብ',
        'settings': 'የጨዋታ ቅንብሮች',
        'instructions': 'መመሪያ',
        'language': 'ቋንቋ',
        'about': 'ስለ ፕሮግራሙ',
        'left_name': 'የግራ ቡድን ስም',
        'right_name': 'የቀኝ ቡድን ስም',
        'match_title': 'የጨዋታ ስም',
        'current_game': 'የአሁኑ ዙር',
        'wins': 'ያሸነፉባቸው ዙሮች',
        'game': 'ዙር {game}',
        'ok': 'እሺ',
        'cancel': 'ሰርዝ',
        'yes': 'አዎ',
        'no': 'አይ',
        'tied': 'ነጥቦቹ እኩል ናቸው። አሸናፊ መመዝገብ አይቻልም።',
        'confirm': '{winner} የዙር {game} አሸናፊ ሆኖ ይመዝገብ?\nነጥብ፦ {score}\nአንድ ዙር ይጨመራል፣ ነጥብ ዜሮ ይሆናል፣ ቀጣዩ ዙር ይጀምራል።',
        'invalid': 'ስም፣ ከዜሮ በላይ የዙር ቁጥር እና የድል ዙሮች አሉታዊ ያልሆኑ ሙሉ ቁጥሮች ያስገቡ።',
        'display_settings': 'የማሳያ ቅንብሮች',
        'display_error': 'የWindows ማሳያ ቅንብሮችን ያረጋግጡ።',
        'direction': 'ግራና ቀኝ የዳኛውን ማያ ይመለከታሉ።',
        'single': 'ነጠላ ማያ ሁነታ',
        'help': 'ላፕቶፕን ከውጫዊ ማሳያ ወይም ቲቪ ጋር ያገናኙ፤ በWindows Extend ይምረጡ።\nየዳኛና የተመልካቾች ነጥቦች በተቃራኒ ቅደም ተከተል በቅጽበት ይመሳሰላሉ።',
        'shortcuts': 'የቁልፍ ሰሌዳ አቋራጮች',
        'developer': 'በWhisker የተሠራ',
        'email': 'ኢሜይል',
        'free': 'ይህ ሶፍትዌር በነፃ ይቀርባል።',
        'rights': 'መብቶች ሁሉ የተጠበቁ ናቸው።',
        'default_left': 'አዲስ አበባ',
        'default_right': 'ባሕር ዳር',
        'default_title': 'የትምህርት ቤቶች ውድድር'},
 'yo': {       'control': 'Ìṣàkóso adájọ́',
        'audience': 'Àfihàn fún olùwò',
        'left_plus': 'Òsì +1',
        'left_minus': 'Òsì -1',
        'swap': 'Pààrọ̀ ẹgbẹ́',
        'reset': 'Dá àmì padà sí òdo',
        'edit_names': 'Ṣàtúnṣe ẹgbẹ́',
        'fullscreen': 'Gbogbo ojú ìbòjú',
        'right_minus': 'Ọ̀tún -1',
        'right_plus': 'Ọ̀tún +1',
        'start': 'Bẹ̀rẹ̀ aago',
        'pause': 'Dá aago dúró díẹ̀',
        'reset_clock': 'Dá aago padà',
        'record': 'Ṣàkọsílẹ̀ eré',
        'settings': 'Ètò ìdíje',
        'instructions': 'Ìtọ́sọ́nà',
        'language': 'Èdè',
        'about': 'Nípa ètò',
        'left_name': 'Orúkọ ẹgbẹ́ òsì',
        'right_name': 'Orúkọ ẹgbẹ́ ọ̀tún',
        'match_title': 'Orúkọ ìdíje',
        'current_game': 'Eré tó ń lọ',
        'wins': 'Àwọn eré tí a ṣẹ́gun',
        'game': 'Eré {game}',
        'ok': 'Ó dáa',
        'cancel': 'Fagilé',
        'yes': 'Bẹ́ẹ̀ni',
        'no': 'Rárá',
        'tied': 'Àmì dọ́gba. A kò lè ṣàkọsílẹ̀ aṣẹ́gun.',
        'confirm': 'Ṣe a ó ṣàkọsílẹ̀ {winner} gẹ́gẹ́ bí aṣẹ́gun eré {game}?\nÀmì: {score}\nA fi eré kan kún aṣẹ́gun, àmì padà sí òdo, eré tuntun bẹ̀rẹ̀.',
        'invalid': 'Tẹ orúkọ, nọ́ńbà eré tó ju òdo lọ àti iye odidi tí kò kéré ju òdo lọ fún eré tí a ṣẹ́gun.',
        'display_settings': 'Ètò ojú ìbòjú',
        'display_error': 'Ṣàyẹ̀wò ètò ojú ìbòjú Windows.',
        'direction': 'Òsì àti ọ̀tún jẹ́ ti ojú ìbòjú adájọ́.',
        'single': 'Ojú ìbòjú kan',
        'help': 'So kọ̀ǹpútà alágbèéká mọ́ ojú ìbòjú òde tàbí TV, yan Extend ní Windows.\nÀmì adájọ́ àti olùwò hàn ní ìtòlẹ́sẹẹsẹ òdìkejì ní àkókò kan náà.',
        'shortcuts': 'Ọ̀nà abuja bọ́tìnì',
        'developer': 'Whisker ló ṣe é',
        'email': 'Ímeèlì',
        'free': 'Ètò yìí jẹ́ ọ̀fẹ́.',
        'rights': 'Gbogbo ẹ̀tọ́ wà ní ìpamọ́.',
        'default_left': 'Ìbàdàn',
        'default_right': 'Ilé-Ifẹ̀',
        'default_title': 'Ìdíje láàárín ilé ẹ̀kọ́'},
 'af': {       'control': 'Skeidsregterbeheer',
        'audience': 'Toeskouerskerm',
        'left_plus': 'Links +1',
        'left_minus': 'Links -1',
        'swap': 'Ruil kante',
        'reset': 'Stel telling terug',
        'edit_names': 'Wysig spanne',
        'fullscreen': 'Volskerm',
        'right_minus': 'Regs -1',
        'right_plus': 'Regs +1',
        'start': 'Begin tydhouer',
        'pause': 'Onderbreek tydhouer',
        'reset_clock': 'Stel tydhouer terug',
        'record': 'Teken stel aan',
        'settings': 'Wedstrydinstellings',
        'instructions': 'Instruksies',
        'language': 'Taal',
        'about': 'Oor',
        'left_name': 'Linkerspan se naam',
        'right_name': 'Regterspan se naam',
        'match_title': 'Wedstrydnaam',
        'current_game': 'Huidige stel',
        'wins': 'Stelle gewen',
        'game': 'Stel {game}',
        'ok': 'Goed',
        'cancel': 'Kanselleer',
        'yes': 'Ja',
        'no': 'Nee',
        'tied': 'Die telling is gelykop. Geen wenner kan aangeteken word nie.',
        'confirm': 'Teken {winner} as wenner van stel {game} aan?\nTelling: {score}\nDie wenner kry een stel, die telling word teruggestel en die volgende stel begin.',
        'invalid': "Voer 'n wedstrydnaam, positiewe stelnommer en nie-negatiewe heelgetalle vir stelle gewen in.",
        'display_settings': 'Skerminstellings',
        'display_error': 'Kontroleer die Windows-skerminstellings.',
        'direction': 'Links en regs verwys na die skeidsregterskerm.',
        'single': 'Enkelskermmodus',
        'help': "Koppel 'n skootrekenaar aan 'n eksterne monitor of TV en kies Extend in Windows.\nDie skeidsregter en toeskouers se tellings word omgekeerd getoon en intyds gesinchroniseer.",
        'shortcuts': 'Sleutelbordkortpaaie',
        'developer': 'Ontwikkel deur Whisker',
        'email': 'E-pos',
        'free': 'Hierdie sagteware is gratis.',
        'rights': 'Alle regte voorbehou.',
        'default_left': 'Kaapstad',
        'default_right': 'Paarl',
        'default_title': 'Interskolekompetisie'},
 'zu': {       'control': 'Ukulawula kukanompempe',
        'audience': 'Isikrini sababukeli',
        'left_plus': 'Kwesobunxele +1',
        'left_minus': 'Kwesobunxele -1',
        'swap': 'Shintsha izinhlangothi',
        'reset': 'Setha amaphuzu kuziro',
        'edit_names': 'Hlela amaqembu',
        'fullscreen': 'Isikrini esigcwele',
        'right_minus': 'Kwesokudla -1',
        'right_plus': 'Kwesokudla +1',
        'start': 'Qala isibali sesikhathi',
        'pause': 'Misa isibali okwesikhashana',
        'reset_clock': 'Setha kabusha isibali',
        'record': 'Rekhoda isethi',
        'settings': 'Izilungiselelo zomdlalo',
        'instructions': 'Imiyalelo',
        'language': 'Ulimi',
        'about': 'Mayelana nohlelo',
        'left_name': 'Igama leqembu lesobunxele',
        'right_name': 'Igama leqembu lesokudla',
        'match_title': 'Igama lomdlalo',
        'current_game': 'Isethi yamanje',
        'wins': 'Amasethi awiniwe',
        'game': 'Isethi {game}',
        'ok': 'Kulungile',
        'cancel': 'Khansela',
        'yes': 'Yebo',
        'no': 'Cha',
        'tied': 'Amaphuzu ayalingana. Owinile akakwazi ukuqoshwa.',
        'confirm': 'Qopha {winner} njengomnqobi wesethi {game}?\nAmaphuzu: {score}\nUmnqobi uthola isethi eyodwa, amaphuzu abuyela kuziro bese kuqala isethi elandelayo.',
        'invalid': 'Faka igama lomdlalo, inombolo yesethi engaphezu kukaziro nezinombolo eziphelele ezingekho ngaphansi '
                   'kukaziro zamasethi awiniwe.',
        'display_settings': 'Izilungiselelo zesikrini',
        'display_error': 'Hlola izilungiselelo zesikrini ku-Windows.',
        'direction': 'Kwesobunxele nakwesokudla kubhekisela esikrinini sikanompempe.',
        'single': 'Imodi yesikrini esisodwa',
        'help': 'Xhuma ilaptop emonitheni yangaphandle noma i-TV, ukhethe Extend ku-Windows.\nAmaphuzu kanompempe nawababukeli aphendukile futhi avumelaniswa ngesikhathi sangempela.',
        'shortcuts': 'Izinqamuleli zekhibhodi',
        'developer': 'Kwenziwe ngu-Whisker',
        'email': 'I-imeyili',
        'free': 'Lolu hlelo lumahhala.',
        'rights': 'Wonke amalungelo agodliwe.',
        'default_left': 'eThekwini',
        'default_right': 'uMgungundlovu',
        'default_title': 'Umncintiswano wezikole'},
 'so': {       'control': 'Maamulka garsooraha',
        'audience': 'Shaashadda daawadayaasha',
        'left_plus': 'Bidix +1',
        'left_minus': 'Bidix -1',
        'swap': 'Badal dhinacyada',
        'reset': 'Dhibcaha eber ka dhig',
        'edit_names': 'Wax ka beddel kooxaha',
        'fullscreen': 'Shaashad buuxda',
        'right_minus': 'Midig -1',
        'right_plus': 'Midig +1',
        'start': 'Bilow saacadda',
        'pause': 'Hakinta saacadda',
        'reset_clock': 'Dib u deji saacadda',
        'record': 'Diiwaangeli setka',
        'settings': 'Dejinta ciyaarta',
        'instructions': 'Tilmaamo',
        'language': 'Luqad',
        'about': 'Ku saabsan',
        'left_name': 'Magaca kooxda bidix',
        'right_name': 'Magaca kooxda midig',
        'match_title': 'Magaca ciyaarta',
        'current_game': 'Setka hadda',
        'wins': 'Setyada la guuleystay',
        'game': 'Set {game}',
        'ok': 'Hagaag',
        'cancel': 'Jooji',
        'yes': 'Haa',
        'no': 'Maya',
        'tied': 'Dhibcuhu waa isku mid. Lama diiwaangelin karo guuleyste.',
        'confirm': 'Ma loo diiwaangeliyaa {winner} guuleystaha setka {game}?\nDhibco: {score}\nGuuleystaha waxaa loo daraa hal set, dhibcaha eber ayaa laga dhigaa, setka xigana wuu bilaabmaa.',
        'invalid': 'Geli magaca, lambarka setka oo togan iyo tirooyin dhan oo aan tabanayn oo setyada la guuleystay.',
        'display_settings': 'Dejinta shaashadda',
        'display_error': 'Hubi dejinta shaashadda Windows.',
        'direction': 'Bidix iyo midig waxay ku salaysan yihiin shaashadda garsooraha.',
        'single': 'Hal shaashad',
        'help': 'Ku xir laptop-ka shaashad dibadeed ama TV, ka dooro Extend gudaha Windows.\nDhibcaha garsooraha iyo daawadayaasha waxay u muuqdaan si rogan oo isku wakhti ah.',
        'shortcuts': 'Furayaasha gaagaaban',
        'developer': 'Waxaa sameeyay Whisker',
        'email': 'Iimayl',
        'free': 'Barnaamijkani waa bilaash.',
        'rights': 'Dhammaan xuquuqda way dhowran yihiin.',
        'default_left': 'Muqdisho',
        'default_right': 'Hargeysa',
        'default_title': 'Tartanka dugsiyada'},
 'ig': {       'control': 'Njikwa onye ọka ikpe',
        'audience': 'Ihuenyo ndị na-ekiri',
        'left_plus': 'Aka ekpe +1',
        'left_minus': 'Aka ekpe -1',
        'swap': 'Gbanwee akụkụ',
        'reset': 'Weghachi akara na efu',
        'edit_names': 'Dezie otu',
        'fullscreen': 'Ihuenyo zuru ezu',
        'right_minus': 'Aka nri -1',
        'right_plus': 'Aka nri +1',
        'start': 'Malite oge',
        'pause': 'Kwụsị oge nwa oge',
        'reset_clock': 'Weghachi oge na efu',
        'record': 'Dekọọ setị',
        'settings': 'Ntọala egwuregwu',
        'instructions': 'Ntuziaka',
        'language': 'Asụsụ',
        'about': 'Banyere mmemme',
        'left_name': 'Aha otu aka ekpe',
        'right_name': 'Aha otu aka nri',
        'match_title': 'Aha egwuregwu',
        'current_game': 'Setị ugbu a',
        'wins': 'Setị e meriri',
        'game': 'Setị {game}',
        'ok': 'Ọ dị mma',
        'cancel': 'Kagbuo',
        'yes': 'Ee',
        'no': 'Mba',
        'tied': 'Akara hà nhata. Enweghị ike idekọ onye mmeri.',
        'confirm': 'A ga-edekọ {winner} dị ka onye mmeri nke setị {game}?\nAkara: {score}\nOnye mmeri na-enweta otu setị, akara alaghachi efu, setị ọzọ amalite.',
        'invalid': 'Tinye aha, ọnụọgụ setị karịrị efu na ọnụọgụ zuru ezu na-abụghị nke na-erughị efu maka setị e meriri.',
        'display_settings': 'Ntọala ihuenyo',
        'display_error': 'Lelee ntọala ihuenyo Windows.',
        'direction': 'Aka ekpe na aka nri dabere na ihuenyo onye ọka ikpe.',
        'single': 'Ụdị otu ihuenyo',
        'help': "Jikọọ laptọọpụ na ihuenyo mpụga ma ọ bụ TV, họrọ Extend n'ime Windows.\nAkara onye ọka ikpe na ndị na-ekiri na-apụta n'usoro ntụgharị ma na-emekọrịta ozugbo.",
        'shortcuts': 'Ụzọ mkpirisi ahụigodo',
        'developer': 'Whisker mepụtara ya',
        'email': 'Ozi-e',
        'free': "Mmemme a bụ n'efu.",
        'rights': 'Edebere ikike niile.',
        'default_left': 'Enugwu',
        'default_right': 'Ọnịcha',
        'default_title': "Asọmpi n'etiti ụlọ akwụkwọ"}}

EXIT_FULLSCREEN = {'en': 'Exit Fullscreen',
 'zh-TW': '退出全螢幕',
 'zh-CN': '退出全屏',
 'ms': 'Keluar Skrin Penuh',
 'id': 'Keluar layar penuh',
 'fr': 'Quitter le plein écran',
 'es': 'Salir de pantalla completa',
 'pt': 'Sair da tela cheia',
 'fil': 'Lumabas sa buong screen',
 'vi': 'Thoát toàn màn hình',
 'th': 'ออกจากเต็มจอ',
 'my': 'မျက်နှာပြင်အပြည့်မှ ထွက်ရန်',
 'km': 'ចាកចេញពីពេញអេក្រង់',
 'lo': 'ອອກຈາກເຕັມຈໍ',
 'ar': 'الخروج من ملء الشاشة',
 'hi': 'पूर्ण स्क्रीन से बाहर',
 'bn': 'পূর্ণ স্ক্রিন থেকে বের হন',
 'ur': 'پوری اسکرین سے باہر',
    'de': 'Vollbild verlassen',
    'ja': '全画面表示を終了',
    'ko': '전체 화면 종료',
    'ru': 'Выйти из полноэкранного режима',
    'nl': 'Volledig scherm verlaten',
    'sv': 'Avsluta helskärm',
    'nb': 'Avslutt fullskjerm',
    'da': 'Afslut fuld skærm',
    'fi': 'Poistu koko näytöstä',
    'is': 'Hætta í heilskjá',
    'it': 'Esci da schermo intero',
    'el': 'Έξοδος από πλήρη οθόνη',
    'sr': 'Изађи из целог екрана',
    'hr': 'Izađi iz cijelog zaslona',
    'ca': 'Surt de pantalla completa',
    'sq': 'Dil nga ekrani i plotë',
    'sl': 'Zapusti celozaslonski način',
    'mk': 'Излези од цел екран',
    'tr': 'Tam ekrandan çık',
    'fa': 'خروج از تمام صفحه',
    'uz': 'Toʻliq ekrandan chiqish',
    'ps': 'له بشپړې پردې وتل',
    'kk': 'Толық экраннан шығу',
    'mn': 'Бүтэн дэлгэцээс гарах',
    'az': 'Tam ekrandan çıx',
    'ku': 'Ji ekrana tijî derkeve',
    'prs': 'خروج از تمام صفحه',
    'ky': 'Толук экрандан чыгуу',
    'tg': 'Баромадан аз экрани пурра',
    'tk': 'Doly ekrandan çyk',
    'pt-BR': 'Sair da tela cheia',
    'qu': "Hunt'a pantallamanta lluqsiy",
    'gn': 'Esẽ pantalla tuichakuégui',
    'ay': 'Phuqhat pantallat mistuña',
    'sw': 'Ondoka kwenye skrini nzima',
    'ha': 'Fita daga cikakken allo',
    'am': 'ከሙሉ ማያ ውጣ',
    'yo': 'Jáde ní gbogbo ojú ìbòjú',
    'af': 'Verlaat volskerm',
    'zu': 'Phuma esikrinini esigcwele',
    'so': 'Ka bax shaashad buuxda',
    'ig': 'Pụọ na ihuenyo zuru ezu',
}
for _code, _label in EXIT_FULLSCREEN.items():
    TRANSLATIONS[_code]["exit_fullscreen"] = _label

LANGUAGE_CONFIRM = {'en': 'Switch language to {language}?',
 'zh-TW': '確定要切換語言為「{language}」嗎？',
 'zh-CN': '确定要切换语言为“{language}”吗？',
 'ms': 'Tukar bahasa kepada {language}?',
 'id': 'Ubah bahasa ke {language}?',
 'fr': 'Changer la langue en {language} ?',
 'es': '¿Cambiar el idioma a {language}?',
 'pt': 'Alterar o idioma para {language}?',
 'fil': 'Palitan ang wika sa {language}?',
 'vi': 'Chuyển ngôn ngữ sang {language}?',
 'th': 'เปลี่ยนภาษาเป็น {language} หรือไม่?',
 'my': 'ဘာသာစကားကို {language} သို့ ပြောင်းမလား။',
 'km': 'ប្ដូរភាសាទៅជា {language} ឬ?',
 'lo': 'ປ່ຽນພາສາເປັນ {language} ບໍ?',
 'ar': 'هل تريد تغيير اللغة إلى {language}؟',
 'hi': 'भाषा को {language} में बदलें?',
 'bn': 'ভাষা {language} এ পরিবর্তন করবেন?',
 'ur': 'کیا زبان {language} میں تبدیل کریں؟',
    'de': 'Sprache auf {language} umstellen?',
    'ja': '言語を{language}に切り替えますか？',
    'ko': '언어를 {language}(으)로 변경하시겠습니까?',
    'ru': 'Переключить язык на {language}?',
    'nl': 'Taal wijzigen naar {language}?',
    'sv': 'Byta språk till {language}?',
    'nb': 'Bytte språk til {language}?',
    'da': 'Skift sprog til {language}?',
    'fi': 'Vaihda kieleksi {language}?',
    'is': 'Breyta tungumáli í {language}?',
    'it': 'Cambiare lingua in {language}?',
    'el': 'Αλλαγή γλώσσας σε {language};',
    'sr': 'Променити језик на {language}?',
    'hr': 'Promijeniti jezik na {language}?',
    'ca': "Canviar l'idioma a {language}?",
    'sq': 'Të ndryshohet gjuha në {language}?',
    'sl': 'Spremenim jezik v {language}?',
    'mk': 'Да се смени јазикот на {language}?',
    'tr': 'Dil {language} olarak değiştirilsin mi?',
    'fa': 'زبان به {language} تغییر کند؟',
    'uz': 'Til {language} ga oʻzgartirilsinmi?',
    'ps': 'ژبه {language} ته بدله شي؟',
    'kk': 'Тілді {language} тіліне ауыстыру керек пе?',
    'mn': 'Хэлийг {language} болгон солих уу?',
    'az': 'Dili {language} dilinə dəyişmək istəyirsiniz?',
    'ku': 'Ziman bibe {language}?',
    'prs': 'زبان به {language} تبدیل شود؟',
    'ky': 'Тилди {language} тилине өзгөртөбүзбү?',
    'tg': 'Забон ба {language} иваз шавад?',
    'tk': 'Dil {language} diline üýtgedilsinmi?',
    'pt-BR': 'Alterar o idioma para {language}?',
    'qu': 'Simita {language} nisqaman tikranchikchu?',
    'gn': "Emoambue ñe'ẽ {language}-pe?",
    'ay': "Aru {language} ukar mayjt'ayañati?",
    'sw': 'Badilisha lugha kuwa {language}?',
    'ha': 'Canja harshe zuwa {language}?',
    'am': 'ቋንቋው ወደ {language} ይቀየር?',
    'yo': 'Yí èdè padà sí {language}?',
    'af': 'Verander taal na {language}?',
    'zu': 'Shintsha ulimi lube {language}?',
    'so': 'Luqadda ma loo beddelaa {language}?',
    'ig': 'Gbanwee asụsụ gaa na {language}?',
}
for _code, _message in LANGUAGE_CONFIRM.items():
    TRANSLATIONS[_code]["confirm_language"] = _message

# “队伍面板颜色”支持原有 60 种语言。
TEAM_COLOR_LABELS = {
    "en": "Team panel color",
    "zh-TW": "隊伍面板顏色",
    "zh-CN": "队伍面板颜色",
    "ms": "Warna panel pasukan",
    "id": "Warna panel tim",
    "fr": "Couleur du panneau de l’équipe",
    "es": "Color del panel del equipo",
    "pt": "Cor do painel da equipa",
    "fil": "Kulay ng panel ng koponan",
    "vi": "Màu bảng đội",
    "th": "สีแผงของทีม",
    "my": "အသင်းအကန့်အရောင်",
    "km": "ពណ៌ផ្ទាំងក្រុម",
    "lo": "ສີແຜງຂອງທີມ",
    "ar": "لون لوحة الفريق",
    "hi": "टीम पैनल का रंग",
    "bn": "দলের প্যানেলের রং",
    "ur": "ٹیم پینل کا رنگ",
    'de': 'Farbe des Teambereichs',
    'ja': 'チームパネルの色',
    'ko': '팀 패널 색상',
    'ru': 'Цвет панели команды',
    'nl': 'Kleur teampaneel',
    'sv': 'Lagpanelens färg',
    'nb': 'Lagpanelets farge',
    'da': 'Holdpanelets farve',
    'fi': 'Joukkuepaneelin väri',
    'is': 'Litur liðssvæðis',
    'it': 'Colore pannello squadra',
    'el': 'Χρώμα πλαισίου ομάδας',
    'sr': 'Боја панела екипе',
    'hr': 'Boja panela ekipe',
    'ca': "Color del panell d'equip",
    'sq': 'Ngjyra e panelit të ekipit',
    'sl': 'Barva plošče ekipe',
    'mk': 'Боја на панелот на тимот',
    'tr': 'Takım paneli rengi',
    'fa': 'رنگ پنل تیم',
    'uz': 'Jamoa paneli rangi',
    'ps': 'د لوبډلې د تختې رنګ',
    'kk': 'Команда панелінің түсі',
    'mn': 'Багийн самбарын өнгө',
    'az': 'Komanda panelinin rəngi',
    'ku': 'Rengê panela tîmê',
    'prs': 'رنگ پنل تیم',
    'ky': 'Команда панелинин түсү',
    'tg': 'Ранги панели даста',
    'tk': 'Topar paneliniň reňki',
    'pt-BR': 'Cor do painel da equipe',
    'qu': "Huñupa panelninpa llimp'in",
    'gn': "Aty panel sa'y",
    'ay': 'Tamana panel samipa',
    'sw': 'Rangi ya paneli ya timu',
    'ha': 'Launin allon ƙungiya',
    'am': 'የቡድን ፓነል ቀለም',
    'yo': 'Àwọ̀ pánẹ́lì ẹgbẹ́',
    'af': 'Spanpaneel se kleur',
    'zu': 'Umbala wephaneli yeqembu',
    'so': 'Midabka qaybta kooxda',
    'ig': 'Agba panel otu',
}
for _code, _label in TEAM_COLOR_LABELS.items():
    TRANSLATIONS[_code]["team_color"] = _label


# 浏览按钮、移除按钮、尺寸提示、无效文件提示。
IMAGE_LABELS = {
    "en": ("Browse image…", "Remove image", "Please upload an image of at least 1920 × 1600 pixels with a 6:5 aspect ratio.", "Cannot open this image."),
    "zh-TW": ("瀏覽圖片…", "移除圖片", "請上傳解析度不低於 1920 × 1600 像素且符合 6:5 長寬比的圖片。", "無法開啟此圖片。"),
    "zh-CN": ("浏览图片…", "移除图片", "请上传分辨率不低于 1920 × 1600 像素且符合 6:5 长宽比的图片。", "无法打开此图片。"),
    "ms": ("Pilih imej…", "Buang imej", "Muat naik imej sekurang-kurangnya 1920 × 1600 piksel dengan nisbah 6:5.", "Imej tidak dapat dibuka."),
    "id": ("Pilih gambar…", "Hapus gambar", "Unggah gambar minimal 1920 × 1600 piksel dengan rasio aspek 6:5.", "Gambar tidak dapat dibuka."),
    "fr": ("Choisir une image…", "Retirer l’image", "Choisissez une image d’au moins 1920 × 1600 pixels au format 6:5.", "Impossible d’ouvrir cette image."),
    "es": ("Buscar imagen…", "Quitar imagen", "Sube una imagen de al menos 1920 × 1600 píxeles con relación de aspecto 6:5.", "No se puede abrir esta imagen."),
    "pt": ("Escolher imagem…", "Remover imagem", "Carregue uma imagem de pelo menos 1920 × 1600 píxeis com proporção 6:5.", "Não é possível abrir esta imagem."),
    "fil": ("Pumili ng larawan…", "Alisin ang larawan", "Mag-upload ng larawang hindi bababa sa 1920 × 1600 pixel na may proporsyong 6:5.", "Hindi mabuksan ang larawan."),
    "vi": ("Chọn ảnh…", "Xóa ảnh", "Tải ảnh lên có độ phân giải tối thiểu 1920 × 1600 pixel và tỷ lệ 6:5.", "Không thể mở ảnh này."),
    "th": ("เลือกภาพ…", "ลบภาพ", "อัปโหลดภาพขนาดอย่างน้อย 1920 × 1600 พิกเซล ที่มีอัตราส่วน 6:5", "ไม่สามารถเปิดภาพนี้ได้"),
    "my": ("ပုံရွေးရန်…", "ပုံဖယ်ရန်", "အနည်းဆုံး 1920 × 1600 ပစ်ဇယ်နှင့် 6:5 အချိုးရှိသောပုံကို တင်ပါ။", "ဤပုံကို ဖွင့်၍မရပါ။"),
    "km": ("ជ្រើសរូបភាព…", "លុបរូបភាព", "បញ្ចូលរូបភាពយ៉ាងតិច 1920 × 1600 ភីកសែល និងសមាមាត្រ 6:5។", "មិនអាចបើករូបភាពនេះបានទេ។"),
    "lo": ("ເລືອກຮູບ…", "ລຶບຮູບ", "ອັບໂຫຼດຮູບຂະໜາດຢ່າງໜ້ອຍ 1920 × 1600 ພິກເຊລ ແລະອັດຕາສ່ວນ 6:5.", "ບໍ່ສາມາດເປີດຮູບນີ້ໄດ້"),
    "ar": ("استعراض الصور…", "إزالة الصورة", "حمّل صورة بدقة لا تقل عن 1920 × 1600 بكسل وبنسبة عرض إلى ارتفاع 6:5.", "تعذر فتح هذه الصورة."),
    "hi": ("चित्र चुनें…", "चित्र हटाएँ", "कम से कम 1920 × 1600 पिक्सेल और 6:5 अनुपात वाला चित्र अपलोड करें।", "यह चित्र नहीं खोला जा सकता।"),
    "bn": ("ছবি বাছুন…", "ছবি সরান", "অন্তত 1920 × 1600 পিক্সেল এবং 6:5 অনুপাতের ছবি আপলোড করুন।", "এই ছবি খোলা যায়নি।"),
    "ur": ("تصویر منتخب کریں…", "تصویر ہٹائیں", "کم از کم 1920 × 1600 پکسل اور 6:5 تناسب والی تصویر اپ لوڈ کریں۔", "یہ تصویر کھولی نہیں جا سکی۔"),
    'de': ('Bild auswählen…', 'Bild entfernen', 'Bitte wählen Sie ein Bild mit mindestens 1920 × 1600 Pixeln im Seitenverhältnis 6:5.', 'Dieses Bild kann nicht geöffnet werden.'),
    'ja': ('画像を選択…', '画像を削除', '1920 × 1600 ピクセル以上、縦横比が幅6：高さ5の画像をアップロードしてください。', 'この画像を開けません。'),
    'ko': ('이미지 찾아보기…', '이미지 제거', '해상도가 1920 × 1600픽셀 이상이고 가로세로 비율이 6:5인 이미지를 업로드하세요.', '이 이미지를 열 수 없습니다.'),
    'ru': ('Выбрать изображение…', 'Удалить изображение', 'Загрузите изображение с разрешением не менее 1920 × 1600 пикселей и соотношением сторон 6:5.', 'Не удалось открыть изображение.'),
    'nl': ('Afbeelding kiezen…', 'Afbeelding verwijderen', 'Kies een afbeelding van minimaal 1920 × 1600 pixels met beeldverhouding 6:5.', 'Deze afbeelding kan niet worden geopend.'),
    'sv': ('Välj bild…', 'Ta bort bild', 'Välj en bild på minst 1920 × 1600 pixlar med bildförhållande 6:5.', 'Bilden kan inte öppnas.'),
    'nb': ('Velg bilde…', 'Fjern bilde', 'Velg et bilde på minst 1920 × 1600 piksler med sideforhold 6:5.', 'Bildet kan ikke åpnes.'),
    'da': ('Vælg billede…', 'Fjern billede', 'Vælg et billede på mindst 1920 × 1600 pixels med billedformat 6:5.', 'Billedet kan ikke åbnes.'),
    'fi': ('Valitse kuva…', 'Poista kuva', 'Valitse vähintään 1920 × 1600 pikselin kuva kuvasuhteella 6:5.', 'Kuvaa ei voi avata.'),
    'is': ('Velja mynd…', 'Fjarlægja mynd', 'Veldu mynd að minnsta kosti 1920 × 1600 dílar með hlutföllum 6:5.', 'Ekki er hægt að opna myndina.'),
    'it': ('Scegli immagine…', 'Rimuovi immagine', "Scegli un'immagine di almeno 1920 × 1600 pixel con rapporto 6:5.", "Impossibile aprire l'immagine."),
    'el': ('Επιλογή εικόνας…', 'Αφαίρεση εικόνας', 'Επιλέξτε εικόνα τουλάχιστον 1920 × 1600 pixel με αναλογία 6:5.', 'Δεν είναι δυνατό το άνοιγμα της εικόνας.'),
    'sr': ('Изабери слику…', 'Уклони слику', 'Изаберите слику од најмање 1920 × 1600 пиксела у односу 6:5.', 'Слика се не може отворити.'),
    'hr': ('Odaberi sliku…', 'Ukloni sliku', 'Odaberite sliku od najmanje 1920 × 1600 piksela omjera 6:5.', 'Sliku nije moguće otvoriti.'),
    'ca': ('Tria una imatge…', 'Elimina la imatge', "Trieu una imatge d'almenys 1920 × 1600 píxels i proporció 6:5.", 'No es pot obrir la imatge.'),
    'sq': ('Zgjidh figurën…', 'Hiq figurën', 'Zgjidhni një figurë të paktën 1920 × 1600 pikselë me raport 6:5.', 'Figura nuk mund të hapet.'),
    'sl': ('Izberi sliko…', 'Odstrani sliko', 'Izberite sliko velikosti najmanj 1920 × 1600 slikovnih pik v razmerju 6:5.', 'Slike ni mogoče odpreti.'),
    'mk': ('Избери слика…', 'Отстрани слика', 'Изберете слика со најмалку 1920 × 1600 пиксели и сооднос 6:5.', 'Сликата не може да се отвори.'),
    'tr': ('Görsel seç…', 'Görseli kaldır', 'En az 1920 × 1600 piksel, 6:5 en-boy oranında bir görsel seçin.', 'Görsel açılamıyor.'),
    'fa': ('انتخاب تصویر…', 'حذف تصویر', 'تصویری با حداقل 1920 × 1600 پیکسل و نسبت 6:5 انتخاب کنید.', 'این تصویر باز نمی\u200cشود.'),
    'uz': ('Rasm tanlash…', 'Rasmni olib tashlash', 'Kamida 1920 × 1600 piksel, 6:5 nisbatdagi rasmni tanlang.', 'Rasmni ochib boʻlmadi.'),
    'ps': ('انځور وټاکئ…', 'انځور لرې کول', 'لږ تر لږه 1920 × 1600 پیکسله انځور د 6:5 په تناسب وټاکئ.', 'دا انځور نشي پرانیستل کېدای.'),
    'kk': ('Сурет таңдау…', 'Суретті алып тастау', 'Кемінде 1920 × 1600 пиксель, 6:5 арақатынасты суретті таңдаңыз.', 'Суретті ашу мүмкін емес.'),
    'mn': ('Зураг сонгох…', 'Зураг устгах', 'Дор хаяж 1920 × 1600 пиксел, 6:5 харьцаатай зураг сонгоно уу.', 'Зургийг нээх боломжгүй.'),
    'az': ('Şəkil seç…', 'Şəkli sil', 'Ən azı 1920 × 1600 piksel, 6:5 nisbətli şəkil seçin.', 'Şəkli açmaq mümkün deyil.'),
    'ku': ('Wêne hilbijêre…', 'Wêne rake', 'Wêneyek herî kêm 1920 × 1600 pîksel û bi rêjeya 6:5 hilbijêre.', 'Wêne nayê vekirin.'),
    'prs': ('انتخاب تصویر…', 'حذف تصویر', 'تصویری حداقل 1920 × 1600 پیکسل با نسبت 6:5 انتخاب کنید.', 'تصویر باز شده نمی\u200cتواند.'),
    'ky': ('Сүрөт тандоо…', 'Сүрөттү алып салуу', 'Кеминде 1920 × 1600 пиксел жана 6:5 катышындагы сүрөт тандаңыз.', 'Сүрөт ачылбайт.'),
    'tg': ('Интихоби тасвир…', 'Ҳазфи тасвир', 'Тасвирро бо ҳадди ақал 1920 × 1600 пиксел ва таносуби 6:5 интихоб кунед.', 'Тасвир кушода намешавад.'),
    'tk': ('Surat saýla…', 'Suraty aýyr', 'Iň azyndan 1920 × 1600 piksel we 6:5 gatnaşygy bolan surat saýlaň.', 'Suraty açmak mümkin däl.'),
    'pt-BR': ('Selecionar imagem…', 'Remover imagem', 'Selecione uma imagem de pelo menos 1920 × 1600 pixels, com proporção 6:5.', 'Não foi possível abrir a imagem.'),
    'qu': ("Rikch'ayta akllay…", "Rikch'ayta hurquy", "1920 × 1600 píxel utaq aswan hatun rikch'ayta 6:5 nisqa tupuyuqta akllay.", "Kay rikch'ayta mana kichariy atikun."),
    'gn': ("Eiporavo ta'anga…", "Eipe'a ta'anga", "Eiporavo ta'anga 1920 × 1600 píxel térã hetave, proporción 6:5.", "Ndaikatúi ojeabri ta'anga."),
    'ay': ('Jamuqa ajlliña…', 'Jamuqa apsuña', '1920 × 1600 píxel jan ukax jila 6:5 tupu jamuqa ajlliña.', "Jamuqa jist'arañax janiw atiskiti."),
    'sw': ('Chagua picha…', 'Ondoa picha', 'Chagua picha yenye angalau pikseli 1920 × 1600 na uwiano wa 6:5.', 'Picha haiwezi kufunguliwa.'),
    'ha': ('Zaɓi hoto…', 'Cire hoto', 'Zaɓi hoto aƙalla 1920 × 1600 pixels da rabon 6:5.', 'Ba a iya buɗe hoton ba.'),
    'am': ('ምስል ምረጥ…', 'ምስል አስወግድ', 'ቢያንስ 1920 × 1600 ፒክስል እና 6:5 ምጥጥን ያለው ምስል ይምረጡ።', 'ምስሉን መክፈት አይቻልም።'),
    'yo': ('Yan àwòrán…', 'Yọ àwòrán', 'Yan àwòrán tó kéré tán 1920 × 1600 piksẹli pẹ̀lú ìpín 6:5.', 'A kò lè ṣí àwòrán yìí.'),
    'af': ('Kies prent…', 'Verwyder prent', "Kies 'n prent van minstens 1920 × 1600 pixels met verhouding 6:5.", 'Die prent kan nie oopgemaak word nie.'),
    'zu': ('Khetha isithombe…', 'Susa isithombe', 'Khetha isithombe okungenani amaphikseli angu-1920 × 1600 ngesilinganiso esingu-6:5.', 'Isithombe asikwazi ukuvulwa.'),
    'so': ('Dooro sawir…', 'Ka saar sawirka', 'Dooro sawir ugu yaraan 1920 × 1600 pixels leh saamiga 6:5.', 'Sawirkan lama furi karo.'),
    'ig': ('Họrọ onyonyo…', 'Wepụ onyonyo', 'Họrọ onyonyo opekata mpe 1920 × 1600 pikselụ nwere oke 6:5.', 'Enweghị ike imeghe onyonyo a.'),
}
for _code, _labels in IMAGE_LABELS.items():
    TRANSLATIONS[_code].update(zip(
        ("browse_image", "remove_image", "image_hint", "image_error"), _labels))


FINAL_RESULT_LABELS = {
    "en": ("Announce Final Winner", "End the match and announce the final winner?", "The current game will be recorded first.", "The total games won are tied. A final winner cannot be determined.", "Match Result", "Champion", "Close Result"),
    "zh-TW": ("宣布最終勝方", "確定結束比賽並宣布最終勝方？", "將先記錄目前已分出勝負的一局。", "雙方累計勝局數相同，無法判定最終勝方。", "比賽結果", "優勝隊伍", "關閉結果"),
    "zh-CN": ("宣布最终胜方", "确定结束比赛并宣布最终胜方？", "将先记录当前已分出胜负的一局。", "双方累计胜局数相同，无法判定最终胜方。", "比赛结果", "获胜队伍", "关闭结果"),
    "ms": ("Umum Pemenang Akhir", "Tamatkan perlawanan dan umumkan pemenang akhir?", "Set semasa akan direkodkan dahulu.", "Jumlah set dimenangi seri. Pemenang akhir tidak dapat ditentukan.", "Keputusan Perlawanan", "Juara", "Tutup Keputusan"),
    "id": ("Umumkan Pemenang Akhir", "Akhiri pertandingan dan umumkan pemenang akhir?", "Gim saat ini akan dicatat terlebih dahulu.", "Jumlah kemenangan seri. Pemenang akhir belum dapat ditentukan.", "Hasil Pertandingan", "Juara", "Tutup Hasil"),
    "fr": ("Annoncer le vainqueur final", "Terminer le match et annoncer le vainqueur final ?", "La manche actuelle sera d’abord validée.", "Égalité de manches gagnées : aucun vainqueur final.", "Résultat du match", "Vainqueur", "Fermer le résultat"),
    "es": ("Anunciar ganador final", "¿Finalizar el partido y anunciar el ganador final?", "Primero se registrará el juego actual.", "Empate en juegos ganados. No se puede determinar el ganador final.", "Resultado del partido", "Campeón", "Cerrar resultado"),
    "pt": ("Anunciar vencedor final", "Terminar a partida e anunciar o vencedor final?", "O jogo atual será registado primeiro.", "Empate nos jogos ganhos. Não é possível determinar o vencedor final.", "Resultado da partida", "Campeão", "Fechar resultado"),
    "fil": ("Ipahayag ang huling nanalo", "Tapusin ang laban at ipahayag ang huling nanalo?", "Itatala muna ang kasalukuyang laro.", "Tabla ang bilang ng panalo. Hindi matutukoy ang huling nanalo.", "Resulta ng laban", "Kampeon", "Isara ang resulta"),
    "vi": ("Công bố đội thắng chung cuộc", "Kết thúc trận đấu và công bố đội thắng chung cuộc?", "Ván hiện tại sẽ được ghi nhận trước.", "Số ván thắng bằng nhau. Không thể xác định đội thắng chung cuộc.", "Kết quả trận đấu", "Đội vô địch", "Đóng kết quả"),
    "th": ("ประกาศผู้ชนะสุดท้าย", "จบการแข่งขันและประกาศผู้ชนะสุดท้ายหรือไม่?", "จะบันทึกเกมปัจจุบันก่อน", "จำนวนเกมที่ชนะเท่ากัน ไม่สามารถตัดสินผู้ชนะสุดท้ายได้", "ผลการแข่งขัน", "ผู้ชนะ", "ปิดผลการแข่งขัน"),
    "my": ("နောက်ဆုံးအနိုင်ရသူ ကြေညာရန်", "ပြိုင်ပွဲပြီးဆုံး၍ နောက်ဆုံးအနိုင်ရသူကို ကြေညာမလား။", "လက်ရှိပွဲကို အရင်မှတ်တမ်းတင်မည်။", "အနိုင်ရပွဲအရေအတွက် တူနေ၍ အနိုင်ရသူ မဆုံးဖြတ်နိုင်ပါ။", "ပြိုင်ပွဲရလဒ်", "အနိုင်ရအသင်း", "ရလဒ်ပိတ်ရန်"),
    "km": ("ប្រកាសអ្នកឈ្នះចុងក្រោយ", "បញ្ចប់ការប្រកួត និងប្រកាសអ្នកឈ្នះចុងក្រោយឬ?", "កត់ត្រាវគ្គបច្ចុប្បន្នជាមុន។", "ចំនួនវគ្គឈ្នះស្មើគ្នា មិនអាចកំណត់អ្នកឈ្នះបានទេ។", "លទ្ធផលការប្រកួត", "ក្រុមឈ្នះ", "បិទលទ្ធផល"),
    "lo": ("ປະກາດຜູ້ຊະນະສຸດທ້າຍ", "ຈົບການແຂ່ງຂັນ ແລະປະກາດຜູ້ຊະນະບໍ?", "ຈະບັນທຶກເກມປັດຈຸບັນກ່ອນ.", "ຈໍານວນເກມທີ່ຊະນະເທົ່າກັນ ບໍ່ສາມາດຕັດສິນຜູ້ຊະນະໄດ້.", "ຜົນການແຂ່ງຂັນ", "ຜູ້ຊະນະ", "ປິດຜົນ"),
    "ar": ("إعلان الفائز النهائي", "إنهاء المباراة وإعلان الفائز النهائي؟", "سيتم تسجيل الجولة الحالية أولاً.", "عدد الجولات الفائزة متساوٍ، ولا يمكن تحديد الفائز النهائي.", "نتيجة المباراة", "البطل", "إغلاق النتيجة"),
    "hi": ("अंतिम विजेता घोषित करें", "मैच समाप्त करके अंतिम विजेता घोषित करें?", "वर्तमान खेल पहले दर्ज किया जाएगा।", "जीते गए खेलों की संख्या बराबर है। अंतिम विजेता तय नहीं किया जा सकता।", "मैच परिणाम", "विजेता", "परिणाम बंद करें"),
    "bn": ("চূড়ান্ত বিজয়ী ঘোষণা", "ম্যাচ শেষ করে চূড়ান্ত বিজয়ী ঘোষণা করবেন?", "বর্তমান খেলাটি আগে রেকর্ড করা হবে।", "জয়ের সংখ্যা সমান। চূড়ান্ত বিজয়ী নির্ধারণ করা যাচ্ছে না।", "ম্যাচের ফলাফল", "বিজয়ী দল", "ফলাফল বন্ধ করুন"),
    "ur": ("حتمی فاتح کا اعلان", "میچ ختم کرکے حتمی فاتح کا اعلان کریں؟", "موجودہ کھیل پہلے درج کیا جائے گا۔", "جیتے گئے کھیل برابر ہیں۔ حتمی فاتح کا تعین نہیں کیا جا سکتا۔", "میچ کا نتیجہ", "فاتح ٹیم", "نتیجہ بند کریں"),
    'de': ('Gesamtsieger bekannt geben', 'Wettbewerb beenden und Gesamtsieger bekannt geben?', 'Der aktuelle Satz wird zuerst erfasst.', 'Die Anzahl gewonnener Sätze ist gleich. Ein Gesamtsieger kann nicht ermittelt werden.', 'Wettbewerbsergebnis', 'Siegerteam', 'Ergebnis schließen'),
    'ja': ('総合優勝チームを発表', '試合を終了し、総合優勝チームを発表しますか？', '現在のセットを先に記録します。', '勝利セット数が同じため、総合優勝チームを決定できません。', '試合結果', '優勝チーム', '結果を閉じる'),
    'ko': ('최종 우승 팀 발표', '경기를 종료하고 최종 우승 팀을 발표하시겠습니까?', '현재 세트를 먼저 기록합니다.', '승리 세트 수가 같아 최종 우승 팀을 결정할 수 없습니다.', '경기 결과', '우승 팀', '결과 닫기'),
    'ru': ('Объявить победителя матча', 'Завершить матч и объявить победителя?', 'Сначала будет записана текущая партия.', 'Количество выигранных партий одинаково. Определить победителя матча невозможно.', 'Результат матча', 'Команда-победитель', 'Закрыть результат'),
    'nl': ('Eindwinnaar bekendmaken', 'Wedstrijd beëindigen en eindwinnaar bekendmaken?', 'De huidige set wordt eerst geregistreerd.', 'Het aantal gewonnen sets is gelijk. Geen eindwinnaar mogelijk.', 'Wedstrijdresultaat', 'Kampioen', 'Resultaat sluiten'),
    'sv': ('Meddela slutvinnaren', 'Avsluta matchen och meddela slutvinnaren?', 'Det aktuella setet registreras först.', 'Lika många vunna set. Ingen slutvinnare kan utses.', 'Matchresultat', 'Mästare', 'Stäng resultat'),
    'nb': ('Kunngjør sluttvinner', 'Avslutte kampen og kunngjøre sluttvinneren?', 'Gjeldende sett registreres først.', 'Like mange vunne sett. Sluttvinner kan ikke kåres.', 'Kampresultat', 'Mester', 'Lukk resultat'),
    'da': ('Annoncer den endelige vinder', 'Afslut kampen og annoncer vinderen?', 'Det aktuelle sæt registreres først.', 'Lige mange vundne sæt. Ingen endelig vinder kan findes.', 'Kampresultat', 'Mester', 'Luk resultat'),
    'fi': ('Julista lopullinen voittaja', 'Lopetetaanko ottelu ja julistetaanko voittaja?', 'Nykyinen erä kirjataan ensin.', 'Erävoitot ovat tasan. Lopullista voittajaa ei voi määrittää.', 'Ottelutulos', 'Mestari', 'Sulje tulos'),
    'is': ('Tilkynna lokasigurvegara', 'Ljúka leik og tilkynna lokasigurvegara?', 'Núverandi lota verður skráð fyrst.', 'Jafnt er í unnum lotum. Ekki er hægt að velja lokasigurvegara.', 'Úrslit leiks', 'Meistari', 'Loka úrslitum'),
    'it': ('Annuncia vincitore finale', 'Terminare la partita e annunciare il vincitore finale?', 'Il set corrente sarà registrato prima.', 'Parità di set vinti. Impossibile determinare il vincitore finale.', 'Risultato partita', 'Campione', 'Chiudi risultato'),
    'el': ('Ανακοίνωση τελικού νικητή', 'Λήξη αγώνα και ανακοίνωση τελικού νικητή;', 'Θα καταγραφεί πρώτα το τρέχον σετ.', 'Ισοπαλία στα κερδισμένα σετ. Δεν μπορεί να οριστεί τελικός νικητής.', 'Αποτέλεσμα αγώνα', 'Πρωταθλητής', 'Κλείσιμο αποτελέσματος'),
    'sr': ('Објави коначног победника', 'Завршити меч и објавити коначног победника?', 'Прво ће се уписати тренутни сет.', 'Број освојених сетова је исти. Нема коначног победника.', 'Резултат меча', 'Шампион', 'Затвори резултат'),
    'hr': ('Objavi konačnog pobjednika', 'Završiti utakmicu i objaviti konačnog pobjednika?', 'Prvo će se zabilježiti trenutačni set.', 'Broj osvojenih setova je jednak. Konačni pobjednik nije odrediv.', 'Rezultat utakmice', 'Prvak', 'Zatvori rezultat'),
    'ca': ('Anuncia el guanyador final', 'Acabar el partit i anunciar el guanyador final?', 'Primer es registrarà el set actual.', 'Hi ha empat en sets guanyats. No es pot determinar el guanyador final.', 'Resultat del partit', 'Campió', 'Tanca el resultat'),
    'sq': ('Shpall fituesin përfundimtar', 'Të përfundojë ndeshja dhe të shpallet fituesi?', 'Seti aktual do të regjistrohet i pari.', 'Numri i seteve të fituara është i barabartë. Nuk përcaktohet fituesi përfundimtar.', 'Rezultati i ndeshjes', 'Kampion', 'Mbyll rezultatin'),
    'sl': ('Razglasi končnega zmagovalca', 'Zaključim tekmo in razglasim končnega zmagovalca?', 'Najprej bo zabeležen trenutni niz.', 'Število dobljenih nizov je enako. Končnega zmagovalca ni mogoče določiti.', 'Rezultat tekme', 'Prvak', 'Zapri rezultat'),
    'mk': ('Објави конечен победник', 'Да заврши натпреварот и да се објави победникот?', 'Прво ќе се запише тековниот сет.', 'Освоените сетови се изедначени. Не може да се одреди победник.', 'Резултат од натпреварот', 'Шампион', 'Затвори резултат'),
    'tr': ('Genel galibi açıkla', 'Maç bitirilsin ve genel galip açıklansın mı?', 'Önce mevcut set kaydedilecektir.', 'Kazanılan setler eşit. Genel galip belirlenemiyor.', 'Maç sonucu', 'Şampiyon', 'Sonucu kapat'),
    'fa': ('اعلام برنده نهایی', 'مسابقه پایان یابد و برنده نهایی اعلام شود؟', 'ابتدا ست جاری ثبت می\u200cشود.', 'تعداد ست\u200cهای برده برابر است. برنده نهایی مشخص نمی\u200cشود.', 'نتیجه مسابقه', 'قهرمان', 'بستن نتیجه'),
    'uz': ('Yakuniy gʻolibni eʼlon qilish', 'Uchrashuv tugatilib, yakuniy gʻolib eʼlon qilinsinmi?', 'Avval joriy set qayd etiladi.', 'Yutilgan setlar soni teng. Yakuniy gʻolib aniqlanmaydi.', 'Uchrashuv natijasi', 'Chempion', 'Natijani yopish'),
    'ps': ('وروستی ګټونکی اعلانول', 'سیالي پای ته ورسېږي او وروستی ګټونکی اعلان شي؟', 'اوسنی سیټ به لومړی ثبت شي.', 'د ګټلو سیټونو شمېر برابر دی. وروستی ګټونکی نشي ټاکل کېدای.', 'د سیالۍ پایله', 'اتل', 'پایله تړل'),
    'kk': ('Соңғы жеңімпазды жариялау', 'Матчты аяқтап, соңғы жеңімпазды жариялау керек пе?', 'Алдымен ағымдағы сет тіркеледі.', 'Ұтқан сеттер саны тең. Соңғы жеңімпаз анықталмайды.', 'Матч нәтижесі', 'Чемпион', 'Нәтижені жабу'),
    'mn': ('Эцсийн ялагчийг зарлах', 'Тоглолтыг дуусгаж эцсийн ялагчийг зарлах уу?', 'Одоогийн үеийг эхлээд бүртгэнэ.', 'Хожсон үеийн тоо тэнцүү. Эцсийн ялагчийг тодруулах боломжгүй.', 'Тоглолтын үр дүн', 'Аварга', 'Үр дүнг хаах'),
    'az': ('Yekun qalibi elan et', 'Oyunu bitirib yekun qalibi elan edək?', 'Əvvəlcə cari set qeyd olunacaq.', 'Qazanılan setlər bərabərdir. Yekun qalib müəyyən edilə bilmir.', 'Oyun nəticəsi', 'Çempion', 'Nəticəni bağla'),
    'ku': ('Serketiya dawî ragihîne', 'Maçê biqedîne û serketiya dawî ragihîne?', 'Seta heyî dê pêşî were tomarkirin.', 'Jimara setên bidestxistî wekhev e. Serketiya dawî nayê diyarkirin.', 'Encama maçê', 'Şampiyon', 'Encamê bigire'),
    'prs': ('اعلام برنده نهایی', 'مسابقه ختم شود و برنده نهایی اعلام گردد؟', 'ابتدا ست فعلی ثبت می\u200cشود.', 'تعداد ست\u200cهای برده مساوی است. برنده نهایی تعیین شده نمی\u200cتواند.', 'نتیجه مسابقه', 'قهرمان', 'بستن نتیجه'),
    'ky': ('Акыркы жеңүүчүнү жарыяла', 'Мелдешти аяктап, акыркы жеңүүчүнү жарыялайбызбы?', 'Адегенде учурдагы сет катталат.', 'Уткан сеттердин саны тең. Акыркы жеңүүчү аныкталбайт.', 'Мелдештин жыйынтыгы', 'Чемпион', 'Жыйынтыкты жабуу'),
    'tg': ('Эълони ғолиби ниҳоӣ', 'Мусобиқа анҷом ёбад ва ғолиби ниҳоӣ эълон шавад?', 'Аввал сети ҷорӣ сабт мешавад.', 'Шумораи сетҳои бурда баробар аст. Ғолиби ниҳоӣ муайян намешавад.', 'Натиҷаи мусобиқа', 'Қаҳрамон', 'Пӯшидани натиҷа'),
    'tk': ('Jemleýji ýeňijini yglan et', 'Ýaryşy tamamlap, jemleýji ýeňijini yglan etmelimi?', 'Ilki häzirki set ýazga alynar.', 'Ýeňiş gazanylan setleriň sany deň. Jemleýji ýeňijini kesgitläp bolmaýar.', 'Ýaryşyň netijesi', 'Çempion', 'Netijäni ýap'),
    'pt-BR': ('Anunciar vencedor final', 'Encerrar a partida e anunciar o vencedor final?', 'O set atual será registrado primeiro.', 'O total de sets vencidos está empatado. Não é possível determinar o vencedor final.', 'Resultado da partida', 'Campeão', 'Fechar resultado'),
    'qu': ('Qhipa atipaqta willay', 'Pukllayta tukuchispa qhipa atipaqta willanchikchu?', 'Kunan pukllayta ñawpaqta qillqakunqa.', 'Atipasqa pukllaykuna kikinmi. Qhipa atipaqta mana tariy atikun.', 'Pukllaypa tukukuynin', 'Atipaq', "Tukukuyninta wichq'ay"),
    'gn': ("Emoherakuã aty ipu'akáva", "Oñemohu'ãta ñembosarái ha oñemoherakuãta ipu'akáva?", "Ñembosarái ko'ag̃agua oñemboguapy raẽta.", "Victoria papapy joja. Ndaikatúi ojeporavo aty ipu'akáva.", 'Ñembosarái rembiapo paha', "Aty ipu'akáva", 'Emboty resultado'),
    'ay': ('Qhipa atipiri yatiyaña', 'Anataw tukuyas qhipa atipir yatiyañati?', 'Jichha anataw nayraqat qillqatasini.', 'Atipata anatawinak kikpakiwa. Qhipa atipirix janiw utjkiti.', 'Anataw tukuyawi', 'Atipiri', "Tukuyawi jist'aña"),
    'sw': ('Tangaza mshindi wa mwisho', 'Maliza mechi na utangaze mshindi wa mwisho?', 'Seti ya sasa itarekodiwa kwanza.', 'Idadi ya seti zilizopatikana kwa ushindi ni sawa. Mshindi wa mwisho hawezi kubainishwa.', 'Matokeo ya mechi', 'Bingwa', 'Funga matokeo'),
    'ha': ('Sanar da mai nasara na ƙarshe', 'A ƙare wasa a sanar da mai nasara na ƙarshe?', 'Za a rubuta set na yanzu da farko.', 'Yawan set da aka ci ya yi kunnen doki. Ba a iya tantance mai nasara na ƙarshe ba.', 'Sakamakon wasa', 'Zakara', 'Rufe sakamako'),
    'am': ('የመጨረሻ አሸናፊ አስታውቅ', 'ጨዋታው አብቅቶ አሸናፊው ይገለጽ?', 'የአሁኑ ዙር መጀመሪያ ይመዘገባል።', 'ያሸነፉባቸው ዙሮች ቁጥር እኩል ነው። የመጨረሻ አሸናፊ መወሰን አይቻልም።', 'የጨዋታ ውጤት', 'ሻምፒዮን', 'ውጤት ዝጋ'),
    'yo': ('Kéde aṣẹ́gun ìkẹyìn', 'Parí ìdíje kí a kéde aṣẹ́gun ìkẹyìn?', 'A ó kọ eré tó ń lọ sílẹ̀ kọ́kọ́.', 'Iye eré tí a ṣẹ́gun dọ́gba. A kò lè yan aṣẹ́gun ìkẹyìn.', 'Àbájáde ìdíje', 'Aṣẹ́gun', 'Pa àbájáde'),
    'af': ('Kondig finale wenner aan', 'Beëindig die wedstryd en kondig die finale wenner aan?', 'Die huidige stel word eerste aangeteken.', 'Die getal stelle gewen is gelyk. Geen finale wenner kan bepaal word nie.', 'Wedstryduitslag', 'Kampioen', 'Sluit uitslag'),
    'zu': ('Memezela umnqobi wokugcina', 'Qeda umdlalo umemezele umnqobi wokugcina?', 'Isethi yamanje izoqoshwa kuqala.', 'Inani lamasethi awiniwe liyalingana. Umnqobi wokugcina akakwazi ukunqunywa.', 'Umphumela womdlalo', 'Umpetha', 'Vala umphumela'),
    'so': ('Ku dhawaaq guuleystaha ugu dambeeya', 'Ciyaarta ma la soo afjaraa oo guuleystaha lagu dhawaaqaa?', 'Setka hadda ayaa marka hore la diiwaangelinayaa.', "Tirada setyada la guuleystay waa isku mid. Guuleystaha ugu dambeeya lama go'aamin karo.", 'Natiijada ciyaarta', 'Horyaal', 'Xir natiijada'),
    'ig': ('Kwupụta onye mmeri ikpeazụ', 'Mechie egwuregwu ma kwupụta onye mmeri ikpeazụ?', 'A ga-edekọ setị ugbu a mbụ.', 'Ọnụọgụ setị e meriri hà nhata. Enweghị ike ikpebi onye mmeri ikpeazụ.', 'Nsonaazụ egwuregwu', 'Onye mmeri', 'Mechie nsonaazụ'),
}
for _code, _labels in FINAL_RESULT_LABELS.items():
    TRANSLATIONS[_code].update(zip(('announce_final', 'final_confirm', 'final_pending', 'final_tied', 'final_result', 'champion', 'close_result'), _labels))


# 新增的 48 种本地化译文；每种语言包含完整的 58 个界面字段。
TRANSLATIONS.update({'yue': {'control': '裁判控制',
         'audience': '觀眾畫面',
         'left_plus': '左邊 +1',
         'left_minus': '左邊 -1',
         'swap': '交換兩邊',
         'reset': '清除比分',
         'edit_names': '修改隊名',
         'fullscreen': '全螢幕',
         'right_minus': '右邊 -1',
         'right_plus': '右邊 +1',
         'start': '開始計時',
         'pause': '暫停計時',
         'reset_clock': '重設計時',
         'record': '記錄本局',
         'settings': '比賽設定',
         'instructions': '使用說明',
         'language': '語言',
         'about': '關於',
         'left_name': '左邊隊名',
         'right_name': '右邊隊名',
         'match_title': '比賽名稱',
         'current_game': '目前局數',
         'wins': '勝出局數',
         'game': '第 {game} 局',
         'ok': '確定',
         'cancel': '取消',
         'yes': '係',
         'no': '唔係',
         'tied': '比分打和，未能記錄勝方。',
         'confirm': '將 {winner} 記錄為第 {game} 局勝方？\n比分：{score}\n勝方加一局，比分清零並開始下一局。',
         'invalid': '請輸入比賽名稱、正整數局數同非負整數勝局數。',
         'display_settings': '顯示設定',
         'display_error': '請檢查 Windows 顯示設定。',
         'direction': '左右以裁判畫面為準。',
         'single': '單螢幕模式',
         'help': '將手提電腦連接外置螢幕或電視，喺 Windows 選擇延伸顯示。\n裁判同觀眾畫面比分左右相反，同步更新。',
         'shortcuts': '鍵盤快捷鍵',
         'developer': '由 Whisker 開發',
         'email': '電郵',
         'free': '本軟件免費提供。',
         'rights': '版權所有。',
         'default_left': '香港',
         'default_right': '廣州',
         'default_title': '校際比賽',
         'exit_fullscreen': '離開全螢幕',
         'confirm_language': '切換語言做 {language}？',
         'team_color': '隊伍面板顏色',
         'browse_image': '揀相片…',
         'remove_image': '移除相片',
         'image_hint': '請上載最少 1920 × 1600 像素、長寬比 6:5 嘅圖片。',
         'image_error': '打唔開呢張圖片。',
         'announce_final': '宣布最終勝方',
         'final_confirm': '結束比賽同宣布最終勝方？',
         'final_pending': '會先記錄本局。',
         'final_tied': '總勝局數相同，未能決定最終勝方。',
         'final_result': '比賽結果',
         'champion': '冠軍',
         'close_result': '關閉結果'},
 'jv': {'control': 'Kontrol wasit',
        'audience': 'Layar pamirsa',
        'left_plus': 'Kiwa +1',
        'left_minus': 'Kiwa -1',
        'swap': 'Ijol sisih',
        'reset': 'Reset skor',
        'edit_names': 'Sunting tim',
        'fullscreen': 'Layar wutuh',
        'right_minus': 'Tengen -1',
        'right_plus': 'Tengen +1',
        'start': 'Wiwiti wektu',
        'pause': 'Ngaso wektu',
        'reset_clock': 'Reset wektu',
        'record': 'Cathet babak',
        'settings': 'Setelan tandhing',
        'instructions': 'Pandhuan',
        'language': 'Basa',
        'about': 'Babagan',
        'left_name': 'Jeneng tim kiwa',
        'right_name': 'Jeneng tim tengen',
        'match_title': 'Judhul tandhing',
        'current_game': 'Babak saiki',
        'wins': 'Babak menang',
        'game': 'Babak {game}',
        'ok': 'OK',
        'cancel': 'Batal',
        'yes': 'Ya',
        'no': 'Ora',
        'tied': 'Skor padha. Durung bisa nyathet pemenang.',
        'confirm': 'Cathet {winner} minangka pemenang babak {game}?\nSkor: {score}\nTambah siji babak menang, skor direset lan babak sabanjure diwiwiti.',
        'invalid': 'Lebokna judhul, nomer babak positif lan cacah menang ora negatif.',
        'display_settings': 'Setelan layar',
        'display_error': 'Priksa setelan layar Windows.',
        'direction': 'Kiwa lan tengen manut layar wasit.',
        'single': 'Mode layar siji',
        'help': 'Sambungna laptop menyang monitor utawa TV njaba, pilih Extend ing Windows.\nSkor wasit lan pamirsa kuwalik lan dianyari bebarengan.',
        'shortcuts': 'Trabasan keyboard',
        'developer': 'Digawe dening Whisker',
        'email': 'Email',
        'free': 'Piranti lunak iki gratis.',
        'rights': 'Kabeh hak dilindhungi.',
        'default_left': 'Surakarta',
        'default_right': 'Yogyakarta',
        'default_title': 'Lomba antar sekolah',
        'exit_fullscreen': 'Metu layar wutuh',
        'confirm_language': 'Ganti basa dadi {language}?',
        'team_color': 'Werna panel tim',
        'browse_image': 'Pilih gambar…',
        'remove_image': 'Busak gambar',
        'image_hint': 'Pilih gambar paling ora 1920 × 1600 piksel kanthi rasio 6:5.',
        'image_error': 'Gambar ora bisa dibukak.',
        'announce_final': 'Umumake pemenang pungkasan',
        'final_confirm': 'Rampungake tandhing lan umumake pemenang pungkasan?',
        'final_pending': 'Babak saiki dicathet dhisik.',
        'final_tied': 'Cacah babak menang padha. Pemenang pungkasan ora bisa ditemtokake.',
        'final_result': 'Asil tandhing',
        'champion': 'Juara',
        'close_result': 'Tutup asil'},
 'su': {'control': 'Kadali wasit',
        'audience': 'Layar panongton',
        'left_plus': 'Kénca +1',
        'left_minus': 'Kénca -1',
        'swap': 'Tukeur sisi',
        'reset': 'Reset skor',
        'edit_names': 'Édit tim',
        'fullscreen': 'Layar pinuh',
        'right_minus': 'Katuhu -1',
        'right_plus': 'Katuhu +1',
        'start': 'Mimitian waktu',
        'pause': 'Reureuh waktu',
        'reset_clock': 'Reset waktu',
        'record': 'Catet babak',
        'settings': 'Setélan pertandingan',
        'instructions': 'Pituduh',
        'language': 'Basa',
        'about': 'Ngeunaan',
        'left_name': 'Ngaran tim kénca',
        'right_name': 'Ngaran tim katuhu',
        'match_title': 'Judul pertandingan',
        'current_game': 'Babak ayeuna',
        'wins': 'Babak dimeunangkeun',
        'game': 'Babak {game}',
        'ok': 'OK',
        'cancel': 'Batal',
        'yes': 'Enya',
        'no': 'Henteu',
        'tied': 'Skor sarua. Teu bisa nyatet nu meunang.',
        'confirm': 'Catet {winner} salaku nu meunang babak {game}?\nSkor: {score}\nTambah hiji babak meunang, skor direset jeung babak salajengna dimimitian.',
        'invalid': 'Lebetkeun judul, nomer babak positif jeung jumlah meunang teu négatif.',
        'display_settings': 'Setélan layar',
        'display_error': 'Pariksa setélan layar Windows.',
        'direction': 'Kénca jeung katuhu nurutkeun layar wasit.',
        'single': 'Modeu hiji layar',
        'help': 'Sambungkeun laptop ka monitor atawa TV luar, pilih Extend dina Windows.\nSkor wasit jeung panongton tibalik sarta disingkronkeun.',
        'shortcuts': 'Potong kompas kibor',
        'developer': 'Dijieun ku Whisker',
        'email': 'Surélék',
        'free': 'Parangkat lunak ieu gratis.',
        'rights': 'Sadaya hak ditangtayungan.',
        'default_left': 'Bandung',
        'default_right': 'Tasikmalaya',
        'default_title': 'Pasanggiri antarsakola',
        'exit_fullscreen': 'Kaluar layar pinuh',
        'confirm_language': 'Ganti basa jadi {language}?',
        'team_color': 'Warna panel tim',
        'browse_image': 'Pilih gambar…',
        'remove_image': 'Pupus gambar',
        'image_hint': 'Pilih gambar sahenteuna 1920 × 1600 piksel kalayan babandingan 6:5.',
        'image_error': 'Gambar teu bisa dibuka.',
        'announce_final': 'Bewarakeun juara ahir',
        'final_confirm': 'Rengsekeun pertandingan jeung bewarakeun juara ahir?',
        'final_pending': 'Babak ayeuna dicatet heula.',
        'final_tied': 'Jumlah babak meunang sarua. Juara ahir teu bisa ditangtukeun.',
        'final_result': 'Hasil pertandingan',
        'champion': 'Juara',
        'close_result': 'Tutup hasil'},
 'ne': {'control': 'निर्णायक नियन्त्रण',
        'audience': 'दर्शक पर्दा',
        'left_plus': 'बायाँ +1',
        'left_minus': 'बायाँ -1',
        'swap': 'पक्ष साट्नुहोस्',
        'reset': 'अङ्क रिसेट',
        'edit_names': 'टोली सम्पादन',
        'fullscreen': 'पूर्ण पर्दा',
        'right_minus': 'दायाँ -1',
        'right_plus': 'दायाँ +1',
        'start': 'समय सुरु',
        'pause': 'समय रोक्नुहोस्',
        'reset_clock': 'समय रिसेट',
        'record': 'खेल दर्ता',
        'settings': 'खेल सेटिङ',
        'instructions': 'निर्देशन',
        'language': 'भाषा',
        'about': 'बारेमा',
        'left_name': 'बायाँ टोलीको नाम',
        'right_name': 'दायाँ टोलीको नाम',
        'match_title': 'प्रतियोगिताको नाम',
        'current_game': 'हालको खेल',
        'wins': 'जितेका खेल',
        'game': 'खेल {game}',
        'ok': 'ठीक छ',
        'cancel': 'रद्द',
        'yes': 'हो',
        'no': 'होइन',
        'tied': 'अङ्क बराबर छ। विजेता दर्ता गर्न सकिँदैन।',
        'confirm': '{winner} लाई खेल {game} को विजेता दर्ता गर्ने?\nअङ्क: {score}\nएक जित थपिन्छ, अङ्क रिसेट हुन्छ र अर्को खेल सुरु हुन्छ।',
        'invalid': 'शीर्षक, धनात्मक खेल नम्बर र ऋणात्मक नभएको जित सङ्ख्या प्रविष्ट गर्नुहोस्।',
        'display_settings': 'पर्दा सेटिङ',
        'display_error': 'Windows को पर्दा सेटिङ जाँच्नुहोस्।',
        'direction': 'बायाँ र दायाँ निर्णायकको पर्दाअनुसार हुन्।',
        'single': 'एक पर्दा मोड',
        'help': 'ल्यापटपलाई बाह्य मनिटर वा टिभीसँग जोडेर Windows मा Extend छान्नुहोस्।\nनिर्णायक र दर्शकका अङ्क उल्टो क्रममा एकै समयमा देखिन्छन्।',
        'shortcuts': 'किबोर्ड सर्टकट',
        'developer': 'Whisker द्वारा विकसित',
        'email': 'इमेल',
        'free': 'यो सफ्टवेयर निःशुल्क छ।',
        'rights': 'सर्वाधिकार सुरक्षित।',
        'default_left': 'काठमाडौं',
        'default_right': 'पोखरा',
        'default_title': 'अन्तरविद्यालय प्रतियोगिता',
        'exit_fullscreen': 'पूर्ण पर्दाबाट बाहिर',
        'confirm_language': 'भाषा {language} मा बदल्ने?',
        'team_color': 'टोली प्यानलको रङ',
        'browse_image': 'तस्बिर छान्नुहोस्…',
        'remove_image': 'तस्बिर हटाउनुहोस्',
        'image_hint': 'कम्तीमा 1920 × 1600 पिक्सेल र 6:5 अनुपातको तस्बिर छान्नुहोस्।',
        'image_error': 'तस्बिर खोल्न सकिएन।',
        'announce_final': 'अन्तिम विजेता घोषणा',
        'final_confirm': 'प्रतियोगिता समाप्त गरी अन्तिम विजेता घोषणा गर्ने?',
        'final_pending': 'हालको खेल पहिले दर्ता हुनेछ।',
        'final_tied': 'जितेका खेल बराबर छन्। अन्तिम विजेता निर्धारण गर्न सकिँदैन।',
        'final_result': 'प्रतियोगिताको नतिजा',
        'champion': 'विजेता',
        'close_result': 'नतिजा बन्द'},
 'bho': {'control': 'रेफरी नियंत्रण',
         'audience': 'दर्शक परदा',
         'left_plus': 'बायाँ +1',
         'left_minus': 'बायाँ -1',
         'swap': 'पाला बदलीं',
         'reset': 'अंक रीसेट करीं',
         'edit_names': 'टीम संपादित करीं',
         'fullscreen': 'पूरा परदा',
         'right_minus': 'दहिना -1',
         'right_plus': 'दहिना +1',
         'start': 'समय शुरू करीं',
         'pause': 'समय रोकीं',
         'reset_clock': 'समय रीसेट करीं',
         'record': 'खेल दर्ज करीं',
         'settings': 'मैच सेटिंग',
         'instructions': 'निर्देश',
         'language': 'भाषा',
         'about': 'परिचय',
         'left_name': 'बायाँ टीम के नाम',
         'right_name': 'दहिना टीम के नाम',
         'match_title': 'मैच के नाम',
         'current_game': 'अभी के खेल',
         'wins': 'जीतल खेल',
         'game': 'खेल {game}',
         'ok': 'ठीक बा',
         'cancel': 'रद्द',
         'yes': 'हाँ',
         'no': 'ना',
         'tied': 'अंक बराबर बा। विजेता दर्ज ना हो सकेला।',
         'confirm': '{winner} के खेल {game} के विजेता दर्ज करीं?\nअंक: {score}\nएक जीत जुड़ी, अंक शून्य होई आ अगिला खेल शुरू होई।',
         'invalid': 'नाम, धनात्मक खेल नंबर आ गैर-ऋणात्मक जीत संख्या भरीं।',
         'display_settings': 'परदा सेटिंग',
         'display_error': 'Windows के परदा सेटिंग जाँचीं।',
         'direction': 'बायाँ दहिना रेफरी के परदा के हिसाब से बा।',
         'single': 'एक परदा मोड',
         'help': 'लैपटॉप बाहरी मॉनिटर चाहे टीवी से जोड़ीं आ Windows में Extend चुनीं।\nरेफरी आ दर्शक के अंक उलटा क्रम में एक साथ देखाई।',
         'shortcuts': 'कीबोर्ड शॉर्टकट',
         'developer': 'Whisker बनवले बा',
         'email': 'ईमेल',
         'free': 'ई सॉफ्टवेयर मुफ्त बा।',
         'rights': 'सब अधिकार सुरक्षित बा।',
         'default_left': 'आरा',
         'default_right': 'छपरा',
         'default_title': 'अंतर-विद्यालय प्रतियोगिता',
         'exit_fullscreen': 'पूरा परदा से निकलीं',
         'confirm_language': 'भाषा {language} करीं?',
         'team_color': 'टीम पैनल के रंग',
         'browse_image': 'फोटो चुनीं…',
         'remove_image': 'फोटो हटाईं',
         'image_hint': 'कम से कम 1920 × 1600 पिक्सेल आ 6:5 अनुपात के फोटो चुनीं।',
         'image_error': 'फोटो ना खुलल।',
         'announce_final': 'अंतिम विजेता घोषित करीं',
         'final_confirm': 'मैच खतम क के अंतिम विजेता घोषित करीं?',
         'final_pending': 'अभी के खेल पहिले दर्ज होई।',
         'final_tied': 'जीतल खेल बराबर बा। अंतिम विजेता तय ना हो सकेला।',
         'final_result': 'मैच परिणाम',
         'champion': 'विजेता',
         'close_result': 'परिणाम बंद करीं'},
 'or': {'control': 'ରେଫରି ନିୟନ୍ତ୍ରଣ',
        'audience': 'ଦର୍ଶକ ପରଦା',
        'left_plus': 'ବାମ +1',
        'left_minus': 'ବାମ -1',
        'swap': 'ପାର୍ଶ୍ୱ ବଦଳ',
        'reset': 'ସ୍କୋର ରିସେଟ୍',
        'edit_names': 'ଦଳ ସମ୍ପାଦନା',
        'fullscreen': 'ପୂର୍ଣ୍ଣ ପରଦା',
        'right_minus': 'ଡାହାଣ -1',
        'right_plus': 'ଡାହାଣ +1',
        'start': 'ସମୟ ଆରମ୍ଭ',
        'pause': 'ସମୟ ବିରତି',
        'reset_clock': 'ସମୟ ରିସେଟ୍',
        'record': 'ଖେଳ ଲିପିବଦ୍ଧ',
        'settings': 'ମ୍ୟାଚ୍ ସେଟିଂସ୍',
        'instructions': 'ନିର୍ଦ୍ଦେଶ',
        'language': 'ଭାଷା',
        'about': 'ବିଷୟରେ',
        'left_name': 'ବାମ ଦଳର ନାମ',
        'right_name': 'ଡାହାଣ ଦଳର ନାମ',
        'match_title': 'ମ୍ୟାଚ୍ ନାମ',
        'current_game': 'ବର୍ତ୍ତମାନ ଖେଳ',
        'wins': 'ଜିତିଥିବା ଖେଳ',
        'game': 'ଖେଳ {game}',
        'ok': 'ଠିକ୍ ଅଛି',
        'cancel': 'ବାତିଲ',
        'yes': 'ହଁ',
        'no': 'ନା',
        'tied': 'ସ୍କୋର ସମାନ। ବିଜେତା ଲିପିବଦ୍ଧ ହୋଇପାରିବ ନାହିଁ।',
        'confirm': '{winner} କୁ ଖେଳ {game} ର ବିଜେତା ଭାବେ ଲିପିବଦ୍ଧ କରିବେ?\nସ୍କୋର: {score}\nଗୋଟିଏ ଜୟ ଯୋଡ଼ି ହେବ, ସ୍କୋର ଶୂନ୍ୟ ହେବ ଓ ପରବର୍ତ୍ତୀ ଖେଳ ଆରମ୍ଭ ହେବ।',
        'invalid': 'ନାମ, ଧନାତ୍ମକ ଖେଳ ସଂଖ୍ୟା ଓ ଅଣଋଣାତ୍ମକ ଜୟ ସଂଖ୍ୟା ଦିଅନ୍ତୁ।',
        'display_settings': 'ପରଦା ସେଟିଂସ୍',
        'display_error': 'Windows ପରଦା ସେଟିଂସ୍ ଯାଞ୍ଚ କରନ୍ତୁ।',
        'direction': 'ବାମ ଡାହାଣ ରେଫରି ପରଦା ଅନୁସାରେ।',
        'single': 'ଏକ ପରଦା ମୋଡ୍',
        'help': 'ଲାପଟପ୍\u200cକୁ ବାହ୍ୟ ପରଦା ବା TV ସହ ଯୋଡ଼ି Windows ରେ Extend ବାଛନ୍ତୁ।\nରେଫରି ଓ ଦର୍ଶକ ସ୍କୋର ବିପରୀତ କ୍ରମରେ ଏକାସାଙ୍ଗେ ଦେଖନ୍ତି।',
        'shortcuts': 'କିବୋର୍ଡ ସର୍ଟକଟ୍',
        'developer': 'Whisker ଦ୍ୱାରା ବିକଶିତ',
        'email': 'ଇମେଲ୍',
        'free': 'ଏହି ସଫ୍ଟୱେର୍ ମାଗଣା।',
        'rights': 'ସମସ୍ତ ଅଧିକାର ସଂରକ୍ଷିତ।',
        'default_left': 'ଭୁବନେଶ୍ୱର',
        'default_right': 'କଟକ',
        'default_title': 'ଆନ୍ତଃବିଦ୍ୟାଳୟ ପ୍ରତିଯୋଗିତା',
        'exit_fullscreen': 'ପୂର୍ଣ୍ଣ ପରଦାରୁ ବାହାରନ୍ତୁ',
        'confirm_language': 'ଭାଷା {language} କୁ ବଦଳାଇବେ?',
        'team_color': 'ଦଳ ପ୍ୟାନେଲ ରଙ୍ଗ',
        'browse_image': 'ଛବି ବାଛନ୍ତୁ…',
        'remove_image': 'ଛବି ହଟାନ୍ତୁ',
        'image_hint': 'ଅତିକମରେ 1920 × 1600 ପିକ୍ସେଲ ଓ 6:5 ଅନୁପାତର ଛବି ବାଛନ୍ତୁ।',
        'image_error': 'ଛବି ଖୋଲି ପାରିବ ନାହିଁ।',
        'announce_final': 'ଅନ୍ତିମ ବିଜେତା ଘୋଷଣା',
        'final_confirm': 'ମ୍ୟାଚ୍ ଶେଷ କରି ଅନ୍ତିମ ବିଜେତା ଘୋଷଣା କରିବେ?',
        'final_pending': 'ବର୍ତ୍ତମାନ ଖେଳ ପ୍ରଥମେ ଲିପିବଦ୍ଧ ହେବ।',
        'final_tied': 'ଜୟ ସଂଖ୍ୟା ସମାନ। ଅନ୍ତିମ ବିଜେତା ନିର୍ଣ୍ଣୟ ହୋଇପାରିବ ନାହିଁ।',
        'final_result': 'ମ୍ୟାଚ୍ ଫଳାଫଳ',
        'champion': 'ଚାମ୍ପିଅନ୍',
        'close_result': 'ଫଳାଫଳ ବନ୍ଦ'},
 'mr': {'control': 'पंच नियंत्रण',
        'audience': 'प्रेक्षक स्क्रीन',
        'left_plus': 'डावे +1',
        'left_minus': 'डावे -1',
        'swap': 'बाजू बदला',
        'reset': 'गुण रीसेट',
        'edit_names': 'संघ संपादित करा',
        'fullscreen': 'पूर्ण स्क्रीन',
        'right_minus': 'उजवे -1',
        'right_plus': 'उजवे +1',
        'start': 'वेळ सुरू करा',
        'pause': 'वेळ थांबवा',
        'reset_clock': 'वेळ रीसेट',
        'record': 'डाव नोंदवा',
        'settings': 'सामना सेटिंग्ज',
        'instructions': 'सूचना',
        'language': 'भाषा',
        'about': 'परिचय',
        'left_name': 'डाव्या संघाचे नाव',
        'right_name': 'उजव्या संघाचे नाव',
        'match_title': 'सामन्याचे नाव',
        'current_game': 'सध्याचा डाव',
        'wins': 'जिंकलेले डाव',
        'game': 'डाव {game}',
        'ok': 'ठीक आहे',
        'cancel': 'रद्द',
        'yes': 'होय',
        'no': 'नाही',
        'tied': 'गुण समान आहेत. विजेता नोंदवता येत नाही.',
        'confirm': '{winner} यांना डाव {game} चे विजेते म्हणून नोंदवायचे?\nगुण: {score}\nएक विजय वाढेल, गुण शून्य होतील व पुढील डाव सुरू होईल.',
        'invalid': 'नाव, धन पूर्णांक डाव क्रमांक व ऋण नसलेली विजय संख्या भरा.',
        'display_settings': 'स्क्रीन सेटिंग्ज',
        'display_error': 'Windows स्क्रीन सेटिंग्ज तपासा.',
        'direction': 'डावे उजवे पंचाच्या स्क्रीननुसार आहेत.',
        'single': 'एक स्क्रीन मोड',
        'help': 'लॅपटॉप बाह्य मॉनिटर किंवा टीव्हीला जोडा व Windows मध्ये Extend निवडा.\nपंच व प्रेक्षकांचे गुण उलट क्रमाने एकाच वेळी दिसतात.',
        'shortcuts': 'कीबोर्ड शॉर्टकट',
        'developer': 'Whisker ने विकसित केले',
        'email': 'ईमेल',
        'free': 'हे सॉफ्टवेअर मोफत आहे.',
        'rights': 'सर्व हक्क राखीव.',
        'default_left': 'पुणे',
        'default_right': 'नाशिक',
        'default_title': 'आंतरशालेय स्पर्धा',
        'exit_fullscreen': 'पूर्ण स्क्रीनमधून बाहेर',
        'confirm_language': 'भाषा {language} करायची?',
        'team_color': 'संघ पॅनेलचा रंग',
        'browse_image': 'चित्र निवडा…',
        'remove_image': 'चित्र काढा',
        'image_hint': 'किमान 1920 × 1600 पिक्सेल व 6:5 प्रमाणाचे चित्र निवडा.',
        'image_error': 'चित्र उघडता आले नाही.',
        'announce_final': 'अंतिम विजेता घोषित करा',
        'final_confirm': 'सामना संपवून अंतिम विजेता घोषित करायचा?',
        'final_pending': 'सध्याचा डाव आधी नोंदवला जाईल.',
        'final_tied': 'विजय संख्या समान आहे. अंतिम विजेता ठरवता येत नाही.',
        'final_result': 'सामन्याचा निकाल',
        'champion': 'विजेता',
        'close_result': 'निकाल बंद'},
 'gu': {'control': 'રેફરી નિયંત્રણ',
        'audience': 'દર્શક સ્ક્રીન',
        'left_plus': 'ડાબે +1',
        'left_minus': 'ડાબે -1',
        'swap': 'બાજુ બદલો',
        'reset': 'સ્કોર રીસેટ',
        'edit_names': 'ટીમ સંપાદિત કરો',
        'fullscreen': 'પૂર્ણ સ્ક્રીન',
        'right_minus': 'જમણે -1',
        'right_plus': 'જમણે +1',
        'start': 'સમય શરૂ',
        'pause': 'સમય વિરામ',
        'reset_clock': 'સમય રીસેટ',
        'record': 'રમત નોંધો',
        'settings': 'મેચ સેટિંગ્સ',
        'instructions': 'સૂચનાઓ',
        'language': 'ભાષા',
        'about': 'વિશે',
        'left_name': 'ડાબી ટીમનું નામ',
        'right_name': 'જમણી ટીમનું નામ',
        'match_title': 'મેચનું નામ',
        'current_game': 'હાલની રમત',
        'wins': 'જીતેલી રમતો',
        'game': 'રમત {game}',
        'ok': 'ઠીક છે',
        'cancel': 'રદ કરો',
        'yes': 'હા',
        'no': 'ના',
        'tied': 'સ્કોર સરખો છે. વિજેતા નોંધી શકાતો નથી.',
        'confirm': '{winner} ને રમત {game} ના વિજેતા તરીકે નોંધવા?\nસ્કોર: {score}\nએક જીત ઉમેરાશે, સ્કોર શૂન્ય થશે અને આગલી રમત શરૂ થશે.',
        'invalid': 'નામ, ધનાત્મક રમત નંબર અને બિનઋણાત્મક જીત સંખ્યા દાખલ કરો.',
        'display_settings': 'સ્ક્રીન સેટિંગ્સ',
        'display_error': 'Windows સ્ક્રીન સેટિંગ્સ તપાસો.',
        'direction': 'ડાબું જમણું રેફરીની સ્ક્રીન મુજબ છે.',
        'single': 'એક સ્ક્રીન મોડ',
        'help': 'લેપટોપને બાહ્ય મોનિટર કે ટીવી સાથે જોડો અને Windows માં Extend પસંદ કરો.\nરેફરી અને દર્શકના સ્કોર વિપરીત ક્રમમાં એકસાથે દેખાય છે.',
        'shortcuts': 'કીબોર્ડ શોર્ટકટ',
        'developer': 'Whisker દ્વારા વિકસિત',
        'email': 'ઇમેઇલ',
        'free': 'આ સોફ્ટવેર મફત છે.',
        'rights': 'બધા હક્ક અનામત.',
        'default_left': 'અમદાવાદ',
        'default_right': 'સુરત',
        'default_title': 'આંતરશાળા સ્પર્ધા',
        'exit_fullscreen': 'પૂર્ણ સ્ક્રીનમાંથી બહાર',
        'confirm_language': 'ભાષા {language} કરવી?',
        'team_color': 'ટીમ પેનલનો રંગ',
        'browse_image': 'ચિત્ર પસંદ કરો…',
        'remove_image': 'ચિત્ર દૂર કરો',
        'image_hint': 'ઓછામાં ઓછા 1920 × 1600 પિક્સેલ અને 6:5 ગુણોત્તરનું ચિત્ર પસંદ કરો.',
        'image_error': 'ચિત્ર ખોલી શકાતું નથી.',
        'announce_final': 'અંતિમ વિજેતા જાહેર કરો',
        'final_confirm': 'મેચ પૂરી કરી અંતિમ વિજેતા જાહેર કરવા?',
        'final_pending': 'હાલની રમત પહેલાં નોંધાશે.',
        'final_tied': 'જીતેલી રમતો સરખી છે. અંતિમ વિજેતા નક્કી થઈ શકતો નથી.',
        'final_result': 'મેચ પરિણામ',
        'champion': 'વિજેતા',
        'close_result': 'પરિણામ બંધ'},
 'pa-Guru': {'control': 'ਰੈਫਰੀ ਕੰਟਰੋਲ',
             'audience': 'ਦਰਸ਼ਕ ਸਕਰੀਨ',
             'left_plus': 'ਖੱਬੇ +1',
             'left_minus': 'ਖੱਬੇ -1',
             'swap': 'ਪਾਸੇ ਬਦਲੋ',
             'reset': 'ਸਕੋਰ ਰੀਸੈੱਟ',
             'edit_names': 'ਟੀਮਾਂ ਸੋਧੋ',
             'fullscreen': 'ਪੂਰੀ ਸਕਰੀਨ',
             'right_minus': 'ਸੱਜੇ -1',
             'right_plus': 'ਸੱਜੇ +1',
             'start': 'ਸਮਾਂ ਸ਼ੁਰੂ',
             'pause': 'ਸਮਾਂ ਰੋਕੋ',
             'reset_clock': 'ਸਮਾਂ ਰੀਸੈੱਟ',
             'record': 'ਖੇਡ ਦਰਜ ਕਰੋ',
             'settings': 'ਮੈਚ ਸੈਟਿੰਗਾਂ',
             'instructions': 'ਹਦਾਇਤਾਂ',
             'language': 'ਭਾਸ਼ਾ',
             'about': 'ਬਾਰੇ',
             'left_name': 'ਖੱਬੀ ਟੀਮ ਦਾ ਨਾਂ',
             'right_name': 'ਸੱਜੀ ਟੀਮ ਦਾ ਨਾਂ',
             'match_title': 'ਮੈਚ ਦਾ ਨਾਂ',
             'current_game': 'ਮੌਜੂਦਾ ਖੇਡ',
             'wins': 'ਜਿੱਤੀਆਂ ਖੇਡਾਂ',
             'game': 'ਖੇਡ {game}',
             'ok': 'ਠੀਕ ਹੈ',
             'cancel': 'ਰੱਦ',
             'yes': 'ਹਾਂ',
             'no': 'ਨਹੀਂ',
             'tied': 'ਸਕੋਰ ਬਰਾਬਰ ਹੈ। ਜੇਤੂ ਦਰਜ ਨਹੀਂ ਹੋ ਸਕਦਾ।',
             'confirm': '{winner} ਨੂੰ ਖੇਡ {game} ਦਾ ਜੇਤੂ ਦਰਜ ਕਰੀਏ?\nਸਕੋਰ: {score}\nਇੱਕ ਜਿੱਤ ਜੁੜੇਗੀ, ਸਕੋਰ ਜ਼ੀਰੋ ਹੋਵੇਗਾ ਤੇ ਅਗਲੀ ਖੇਡ ਸ਼ੁਰੂ ਹੋਵੇਗੀ।',
             'invalid': 'ਨਾਂ, ਧਨਾਤਮਕ ਖੇਡ ਨੰਬਰ ਤੇ ਗੈਰ-ਰਿਣਾਤਮਕ ਜਿੱਤਾਂ ਦੀ ਗਿਣਤੀ ਭਰੋ।',
             'display_settings': 'ਸਕਰੀਨ ਸੈਟਿੰਗਾਂ',
             'display_error': 'Windows ਸਕਰੀਨ ਸੈਟਿੰਗਾਂ ਜਾਂਚੋ।',
             'direction': 'ਖੱਬਾ ਸੱਜਾ ਰੈਫਰੀ ਦੀ ਸਕਰੀਨ ਮੁਤਾਬਕ ਹੈ।',
             'single': 'ਇੱਕ ਸਕਰੀਨ ਮੋਡ',
             'help': 'ਲੈਪਟਾਪ ਨੂੰ ਬਾਹਰੀ ਮਾਨੀਟਰ ਜਾਂ ਟੀਵੀ ਨਾਲ ਜੋੜੋ ਤੇ Windows ਵਿੱਚ Extend ਚੁਣੋ।\nਰੈਫਰੀ ਤੇ ਦਰਸ਼ਕ ਸਕੋਰ ਉਲਟ ਕ੍ਰਮ ਵਿੱਚ ਇੱਕੋ ਵੇਲੇ ਵੇਖਦੇ ਹਨ।',
             'shortcuts': 'ਕੀਬੋਰਡ ਸ਼ਾਰਟਕੱਟ',
             'developer': 'Whisker ਵੱਲੋਂ ਵਿਕਸਿਤ',
             'email': 'ਈਮੇਲ',
             'free': 'ਇਹ ਸਾਫਟਵੇਅਰ ਮੁਫ਼ਤ ਹੈ।',
             'rights': 'ਸਾਰੇ ਹੱਕ ਰਾਖਵੇਂ ਹਨ।',
             'default_left': 'ਅੰਮ੍ਰਿਤਸਰ',
             'default_right': 'ਲੁਧਿਆਣਾ',
             'default_title': 'ਅੰਤਰ-ਸਕੂਲ ਮੁਕਾਬਲਾ',
             'exit_fullscreen': 'ਪੂਰੀ ਸਕਰੀਨ ਤੋਂ ਬਾਹਰ',
             'confirm_language': 'ਭਾਸ਼ਾ {language} ਕਰਨੀ ਹੈ?',
             'team_color': 'ਟੀਮ ਪੈਨਲ ਦਾ ਰੰਗ',
             'browse_image': 'ਤਸਵੀਰ ਚੁਣੋ…',
             'remove_image': 'ਤਸਵੀਰ ਹਟਾਓ',
             'image_hint': 'ਘੱਟੋ ਘੱਟ 1920 × 1600 ਪਿਕਸਲ ਤੇ 6:5 ਅਨੁਪਾਤ ਵਾਲੀ ਤਸਵੀਰ ਚੁਣੋ।',
             'image_error': 'ਤਸਵੀਰ ਖੁੱਲ੍ਹ ਨਹੀਂ ਸਕੀ।',
             'announce_final': 'ਅੰਤਿਮ ਜੇਤੂ ਦਾ ਐਲਾਨ',
             'final_confirm': 'ਮੈਚ ਖ਼ਤਮ ਕਰਕੇ ਅੰਤਿਮ ਜੇਤੂ ਦਾ ਐਲਾਨ ਕਰੀਏ?',
             'final_pending': 'ਮੌਜੂਦਾ ਖੇਡ ਪਹਿਲਾਂ ਦਰਜ ਹੋਵੇਗੀ।',
             'final_tied': 'ਜਿੱਤਾਂ ਬਰਾਬਰ ਹਨ। ਅੰਤਿਮ ਜੇਤੂ ਨਹੀਂ ਚੁਣਿਆ ਜਾ ਸਕਦਾ।',
             'final_result': 'ਮੈਚ ਨਤੀਜਾ',
             'champion': 'ਚੈਂਪੀਅਨ',
             'close_result': 'ਨਤੀਜਾ ਬੰਦ'},
 'pa-Arab': {'control': 'ریفری کنٹرول',
             'audience': 'تماشائی سکرین',
             'left_plus': 'کھبے +1',
             'left_minus': 'کھبے -1',
             'swap': 'پاسے بدلو',
             'reset': 'سکور ری سیٹ',
             'edit_names': 'ٹیماں بدلو',
             'fullscreen': 'پوری سکرین',
             'right_minus': 'سجے -1',
             'right_plus': 'سجے +1',
             'start': 'ویلا شروع',
             'pause': 'ویلا روکو',
             'reset_clock': 'ویلا ری سیٹ',
             'record': 'کھیڈ درج کرو',
             'settings': 'میچ سیٹنگاں',
             'instructions': 'ہدایتیں',
             'language': 'بولی',
             'about': 'بارے',
             'left_name': 'کھبی ٹیم دا ناں',
             'right_name': 'سجی ٹیم دا ناں',
             'match_title': 'میچ دا ناں',
             'current_game': 'موجودہ کھیڈ',
             'wins': 'جتیاں کھیڈاں',
             'game': 'کھیڈ {game}',
             'ok': 'ٹھیک اے',
             'cancel': 'رد کرو',
             'yes': 'ہاں',
             'no': 'نئیں',
             'tied': 'سکور برابر اے۔ جیتن والا درج نئیں ہو سکدا۔',
             'confirm': '{winner} نوں کھیڈ {game} دا جیتن والا درج کریے؟\nسکور: {score}\nاک جت ودھے گی، سکور صفر ہووے گا تے اگلی کھیڈ شروع ہووے گی۔',
             'invalid': 'ناں، مثبت کھیڈ نمبر تے غیر منفی جتاں دی گنتی پاؤ۔',
             'display_settings': 'سکرین سیٹنگاں',
             'display_error': 'Windows سکرین سیٹنگاں ویکھو۔',
             'direction': 'کھبا سجا ریفری دی سکرین دے حساب نال اے۔',
             'single': 'اک سکرین موڈ',
             'help': 'لیپ ٹاپ نوں باہرلے مانیٹر یا ٹی وی نال جوڑو تے Windows وچ Extend چنو۔\nریفری تے تماشائی سکور الٹ ترتیب وچ اک ویلے ویکھدے نیں۔',
             'shortcuts': 'کی بورڈ شارٹ کٹ',
             'developer': 'Whisker ولوں تیار',
             'email': 'ای میل',
             'free': 'ایہ سافٹ ویئر مفت اے۔',
             'rights': 'سارے حق محفوظ نیں۔',
             'default_left': 'لاہور',
             'default_right': 'فیصل آباد',
             'default_title': 'سکولاں دا مقابلہ',
             'exit_fullscreen': 'پوری سکرین توں باہر',
             'confirm_language': 'بولی {language} کرنی اے؟',
             'team_color': 'ٹیم پینل دا رنگ',
             'browse_image': 'تصویر چنو…',
             'remove_image': 'تصویر ہٹاؤ',
             'image_hint': 'گھٹ توں گھٹ 1920 × 1600 پکسل تے 6:5 تناسب والی تصویر چنو۔',
             'image_error': 'تصویر نئیں کھل سکی۔',
             'announce_final': 'آخری فاتح دا اعلان',
             'final_confirm': 'میچ مکاؤ تے آخری فاتح دا اعلان کریے؟',
             'final_pending': 'موجودہ کھیڈ پہلاں درج ہووے گی۔',
             'final_tied': 'جتاں برابر نیں۔ آخری فاتح نہیں چنیا جا سکدا۔',
             'final_result': 'میچ دا نتیجہ',
             'champion': 'فاتح',
             'close_result': 'نتیجہ بند کرو'},
 'te': {'control': 'రిఫరీ నియంత్రణ',
        'audience': 'ప్రేక్షకుల తెర',
        'left_plus': 'ఎడమ +1',
        'left_minus': 'ఎడమ -1',
        'swap': 'వైపులు మార్చు',
        'reset': 'స్కోరు రీసెట్',
        'edit_names': 'జట్లు సవరించు',
        'fullscreen': 'పూర్తి తెర',
        'right_minus': 'కుడి -1',
        'right_plus': 'కుడి +1',
        'start': 'సమయం ప్రారంభించు',
        'pause': 'సమయం నిలుపు',
        'reset_clock': 'సమయం రీసెట్',
        'record': 'ఆట నమోదు',
        'settings': 'మ్యాచ్ సెట్టింగ్\u200cలు',
        'instructions': 'సూచనలు',
        'language': 'భాష',
        'about': 'గురించి',
        'left_name': 'ఎడమ జట్టు పేరు',
        'right_name': 'కుడి జట్టు పేరు',
        'match_title': 'మ్యాచ్ పేరు',
        'current_game': 'ప్రస్తుత ఆట',
        'wins': 'గెలిచిన ఆటలు',
        'game': 'ఆట {game}',
        'ok': 'సరే',
        'cancel': 'రద్దు',
        'yes': 'అవును',
        'no': 'కాదు',
        'tied': 'స్కోర్లు సమానం. విజేతను నమోదు చేయలేము.',
        'confirm': '{winner} ను ఆట {game} విజేతగా నమోదు చేయాలా?\nస్కోరు: {score}\nఒక విజయం చేరుతుంది, స్కోరు సున్నా అవుతుంది, తదుపరి ఆట మొదలవుతుంది.',
        'invalid': 'పేరు, ధనాత్మక ఆట సంఖ్య, రుణాత్మకం కాని విజయాల సంఖ్య ఇవ్వండి.',
        'display_settings': 'తెర సెట్టింగ్\u200cలు',
        'display_error': 'Windows తెర సెట్టింగ్\u200cలు చూడండి.',
        'direction': 'ఎడమ కుడి రిఫరీ తెర ప్రకారం.',
        'single': 'ఒక తెర మోడ్',
        'help': 'ల్యాప్\u200cటాప్\u200cను బయట మానిటర్ లేదా టీవీకి జత చేసి Windows లో Extend ఎంచుకోండి.\nరిఫరీ, ప్రేక్షకుల స్కోర్లు వ్యతిరేక క్రమంలో ఒకేసారి కనిపిస్తాయి.',
        'shortcuts': 'కీబోర్డ్ షార్ట్\u200cకట్\u200cలు',
        'developer': 'Whisker అభివృద్ధి చేసింది',
        'email': 'ఈమెయిల్',
        'free': 'ఈ సాఫ్ట్\u200cవేర్ ఉచితం.',
        'rights': 'అన్ని హక్కులు ప్రత్యేకించబడ్డాయి.',
        'default_left': 'విజయవాడ',
        'default_right': 'విశాఖపట్నం',
        'default_title': 'అంతర్ పాఠశాల పోటీ',
        'exit_fullscreen': 'పూర్తి తెర నుండి బయటకు',
        'confirm_language': 'భాషను {language} గా మార్చాలా?',
        'team_color': 'జట్టు ప్యానెల్ రంగు',
        'browse_image': 'చిత్రం ఎంచుకోండి…',
        'remove_image': 'చిత్రం తొలగించండి',
        'image_hint': 'కనీసం 1920 × 1600 పిక్సెల్\u200cలు, 6:5 నిష్పత్తి గల చిత్రం ఎంచుకోండి.',
        'image_error': 'చిత్రం తెరవలేము.',
        'announce_final': 'తుది విజేత ప్రకటన',
        'final_confirm': 'మ్యాచ్ ముగించి తుది విజేతను ప్రకటించాలా?',
        'final_pending': 'ప్రస్తుత ఆట ముందుగా నమోదు అవుతుంది.',
        'final_tied': 'విజయాల సంఖ్య సమానం. తుది విజేతను నిర్ణయించలేము.',
        'final_result': 'మ్యాచ్ ఫలితం',
        'champion': 'విజేత',
        'close_result': 'ఫలితం మూసివేయి'},
 'kn': {'control': 'ತೀರ್ಪುಗಾರರ ನಿಯಂತ್ರಣ',
        'audience': 'ಪ್ರೇಕ್ಷಕರ ಪರದೆ',
        'left_plus': 'ಎಡ +1',
        'left_minus': 'ಎಡ -1',
        'swap': 'ಬದಿ ಬದಲಿಸಿ',
        'reset': 'ಅಂಕ ಮರುಹೊಂದಿಸಿ',
        'edit_names': 'ತಂಡ ತಿದ್ದುಪಡಿ',
        'fullscreen': 'ಪೂರ್ಣ ಪರದೆ',
        'right_minus': 'ಬಲ -1',
        'right_plus': 'ಬಲ +1',
        'start': 'ಸಮಯ ಆರಂಭಿಸಿ',
        'pause': 'ಸಮಯ ವಿರಾಮ',
        'reset_clock': 'ಸಮಯ ಮರುಹೊಂದಿಸಿ',
        'record': 'ಆಟ ದಾಖಲಿಸಿ',
        'settings': 'ಪಂದ್ಯ ಸೆಟ್ಟಿಂಗ್\u200cಗಳು',
        'instructions': 'ಸೂಚನೆಗಳು',
        'language': 'ಭಾಷೆ',
        'about': 'ಕುರಿತು',
        'left_name': 'ಎಡ ತಂಡದ ಹೆಸರು',
        'right_name': 'ಬಲ ತಂಡದ ಹೆಸರು',
        'match_title': 'ಪಂದ್ಯದ ಹೆಸರು',
        'current_game': 'ಪ್ರಸ್ತುತ ಆಟ',
        'wins': 'ಗೆದ್ದ ಆಟಗಳು',
        'game': 'ಆಟ {game}',
        'ok': 'ಸರಿ',
        'cancel': 'ರದ್ದು',
        'yes': 'ಹೌದು',
        'no': 'ಇಲ್ಲ',
        'tied': 'ಅಂಕಗಳು ಸಮವಾಗಿವೆ. ವಿಜೇತರನ್ನು ದಾಖಲಿಸಲಾಗದು.',
        'confirm': '{winner} ಅವರನ್ನು ಆಟ {game} ವಿಜೇತರಾಗಿ ದಾಖಲಿಸಬೇಕೆ?\nಅಂಕ: {score}\nಒಂದು ಗೆಲುವು ಸೇರುತ್ತದೆ, ಅಂಕ ಶೂನ್ಯವಾಗುತ್ತದೆ ಮತ್ತು ಮುಂದಿನ ಆಟ ಆರಂಭವಾಗುತ್ತದೆ.',
        'invalid': 'ಹೆಸರು, ಧನಾತ್ಮಕ ಆಟ ಸಂಖ್ಯೆ ಮತ್ತು ಋಣವಲ್ಲದ ಗೆಲುವಿನ ಸಂಖ್ಯೆ ನಮೂದಿಸಿ.',
        'display_settings': 'ಪರದೆ ಸೆಟ್ಟಿಂಗ್\u200cಗಳು',
        'display_error': 'Windows ಪರದೆ ಸೆಟ್ಟಿಂಗ್\u200cಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.',
        'direction': 'ಎಡ ಬಲ ತೀರ್ಪುಗಾರರ ಪರದೆಯ ಪ್ರಕಾರ.',
        'single': 'ಒಂದೇ ಪರದೆ ಮೋಡ್',
        'help': 'ಲ್ಯಾಪ್\u200cಟಾಪ್ ಅನ್ನು ಹೊರಗಿನ ಮಾನಿಟರ್ ಅಥವಾ ಟಿವಿಗೆ ಸಂಪರ್ಕಿಸಿ Windows ನಲ್ಲಿ Extend ಆಯ್ಕೆಮಾಡಿ.\nತೀರ್ಪುಗಾರ ಮತ್ತು ಪ್ರೇಕ್ಷಕರ ಅಂಕಗಳು ವಿರುದ್ಧ ಕ್ರಮದಲ್ಲಿ ಏಕಕಾಲದಲ್ಲಿ ಕಾಣುತ್ತವೆ.',
        'shortcuts': 'ಕೀಬೋರ್ಡ್ ಶಾರ್ಟ್\u200cಕಟ್\u200cಗಳು',
        'developer': 'Whisker ಅಭಿವೃದ್ಧಿಪಡಿಸಿದೆ',
        'email': 'ಇಮೇಲ್',
        'free': 'ಈ ಸಾಫ್ಟ್\u200cವೇರ್ ಉಚಿತ.',
        'rights': 'ಎಲ್ಲ ಹಕ್ಕುಗಳನ್ನು ಕಾಯ್ದಿರಿಸಲಾಗಿದೆ.',
        'default_left': 'ಬೆಂಗಳೂರು',
        'default_right': 'ಮೈಸೂರು',
        'default_title': 'ಅಂತರ ಶಾಲಾ ಸ್ಪರ್ಧೆ',
        'exit_fullscreen': 'ಪೂರ್ಣ ಪರದೆಯಿಂದ ನಿರ್ಗಮಿಸಿ',
        'confirm_language': 'ಭಾಷೆಯನ್ನು {language} ಗೆ ಬದಲಿಸಬೇಕೆ?',
        'team_color': 'ತಂಡ ಫಲಕದ ಬಣ್ಣ',
        'browse_image': 'ಚಿತ್ರ ಆಯ್ಕೆಮಾಡಿ…',
        'remove_image': 'ಚಿತ್ರ ತೆಗೆದುಹಾಕಿ',
        'image_hint': 'ಕನಿಷ್ಠ 1920 × 1600 ಪಿಕ್ಸೆಲ್ ಮತ್ತು 6:5 ಅನುಪಾತದ ಚಿತ್ರ ಆಯ್ಕೆಮಾಡಿ.',
        'image_error': 'ಚಿತ್ರ ತೆರೆಯಲು ಸಾಧ್ಯವಿಲ್ಲ.',
        'announce_final': 'ಅಂತಿಮ ವಿಜೇತರ ಘೋಷಣೆ',
        'final_confirm': 'ಪಂದ್ಯ ಮುಗಿಸಿ ಅಂತಿಮ ವಿಜೇತರನ್ನು ಘೋಷಿಸಬೇಕೆ?',
        'final_pending': 'ಪ್ರಸ್ತುತ ಆಟವನ್ನು ಮೊದಲು ದಾಖಲಿಸಲಾಗುತ್ತದೆ.',
        'final_tied': 'ಗೆಲುವುಗಳ ಸಂಖ್ಯೆ ಸಮವಾಗಿದೆ. ಅಂತಿಮ ವಿಜೇತರನ್ನು ನಿರ್ಧರಿಸಲಾಗದು.',
        'final_result': 'ಪಂದ್ಯದ ಫಲಿತಾಂಶ',
        'champion': 'ಚಾಂಪಿಯನ್',
        'close_result': 'ಫಲಿತಾಂಶ ಮುಚ್ಚಿ'},
 'ml': {'control': 'റഫറി നിയന്ത്രണം',
        'audience': 'പ്രേക്ഷക സ്ക്രീൻ',
        'left_plus': 'ഇടത് +1',
        'left_minus': 'ഇടത് -1',
        'swap': 'വശങ്ങൾ മാറ്റുക',
        'reset': 'സ്കോർ പുനഃക്രമീകരിക്കുക',
        'edit_names': 'ടീമുകൾ തിരുത്തുക',
        'fullscreen': 'പൂർണ്ണ സ്ക്രീൻ',
        'right_minus': 'വലത് -1',
        'right_plus': 'വലത് +1',
        'start': 'സമയം തുടങ്ങുക',
        'pause': 'സമയം നിർത്തുക',
        'reset_clock': 'സമയം പുനഃക്രമീകരിക്കുക',
        'record': 'കളി രേഖപ്പെടുത്തുക',
        'settings': 'മത്സര ക്രമീകരണങ്ങൾ',
        'instructions': 'നിർദ്ദേശങ്ങൾ',
        'language': 'ഭാഷ',
        'about': 'കുറിച്ച്',
        'left_name': 'ഇടത് ടീമിന്റെ പേര്',
        'right_name': 'വലത് ടീമിന്റെ പേര്',
        'match_title': 'മത്സരത്തിന്റെ പേര്',
        'current_game': 'നിലവിലെ കളി',
        'wins': 'ജയിച്ച കളികൾ',
        'game': 'കളി {game}',
        'ok': 'ശരി',
        'cancel': 'റദ്ദാക്കുക',
        'yes': 'അതെ',
        'no': 'അല്ല',
        'tied': 'സ്കോർ തുല്യമാണ്. വിജയിയെ രേഖപ്പെടുത്താനാകില്ല.',
        'confirm': '{winner} നെ കളി {game} വിജയിയായി രേഖപ്പെടുത്തണോ?\nസ്കോർ: {score}\nഒരു ജയം ചേർക്കും, സ്കോർ പൂജ്യമാകും, അടുത്ത കളി തുടങ്ങും.',
        'invalid': 'പേര്, പോസിറ്റീവ് കളി നമ്പർ, നെഗറ്റീവ് അല്ലാത്ത ജയങ്ങളുടെ എണ്ണം നൽകുക.',
        'display_settings': 'സ്ക്രീൻ ക്രമീകരണങ്ങൾ',
        'display_error': 'Windows സ്ക്രീൻ ക്രമീകരണങ്ങൾ പരിശോധിക്കുക.',
        'direction': 'ഇടതും വലതും റഫറിയുടെ സ്ക്രീൻ അനുസരിച്ചാണ്.',
        'single': 'ഒറ്റ സ്ക്രീൻ മോഡ്',
        'help': 'ലാപ്\u200cടോപ്പ് പുറം മോണിറ്ററിലോ ടിവിയിലോ ബന്ധിപ്പിച്ച് Windows ൽ Extend തിരഞ്ഞെടുക്കുക.\nറഫറിയുടെയും പ്രേക്ഷകരുടെയും സ്കോറുകൾ വിപരീത ക്രമത്തിൽ ഒരേസമയം കാണും.',
        'shortcuts': 'കീബോർഡ് കുറുക്കുവഴികൾ',
        'developer': 'Whisker വികസിപ്പിച്ചത്',
        'email': 'ഇമെയിൽ',
        'free': 'ഈ സോഫ്റ്റ്\u200cവെയർ സൗജന്യമാണ്.',
        'rights': 'എല്ലാ അവകാശങ്ങളും നിക്ഷിപ്തം.',
        'default_left': 'തിരുവനന്തപുരം',
        'default_right': 'കൊച്ചി',
        'default_title': 'അന്തർ വിദ്യാലയ മത്സരം',
        'exit_fullscreen': 'പൂർണ്ണ സ്ക്രീനിൽ നിന്ന് പുറത്തുകടക്കുക',
        'confirm_language': 'ഭാഷ {language} ആക്കണോ?',
        'team_color': 'ടീം പാനൽ നിറം',
        'browse_image': 'ചിത്രം തിരഞ്ഞെടുക്കുക…',
        'remove_image': 'ചിത്രം നീക്കം ചെയ്യുക',
        'image_hint': 'കുറഞ്ഞത് 1920 × 1600 പിക്സലും 6:5 അനുപാതവുമുള്ള ചിത്രം തിരഞ്ഞെടുക്കുക.',
        'image_error': 'ചിത്രം തുറക്കാനായില്ല.',
        'announce_final': 'അന്തിമ വിജയിയെ പ്രഖ്യാപിക്കുക',
        'final_confirm': 'മത്സരം അവസാനിപ്പിച്ച് അന്തിമ വിജയിയെ പ്രഖ്യാപിക്കണോ?',
        'final_pending': 'നിലവിലെ കളി ആദ്യം രേഖപ്പെടുത്തും.',
        'final_tied': 'ജയങ്ങളുടെ എണ്ണം തുല്യമാണ്. അന്തിമ വിജയിയെ നിശ്ചയിക്കാനാകില്ല.',
        'final_result': 'മത്സര ഫലം',
        'champion': 'ചാമ്പ്യൻ',
        'close_result': 'ഫലം അടയ്ക്കുക'},
 'ta': {'control': 'நடுவர் கட்டுப்பாடு',
        'audience': 'பார்வையாளர் திரை',
        'left_plus': 'இடது +1',
        'left_minus': 'இடது -1',
        'swap': 'பக்கங்களை மாற்று',
        'reset': 'புள்ளிகளை மீட்டமை',
        'edit_names': 'அணிகளைத் திருத்து',
        'fullscreen': 'முழுத் திரை',
        'right_minus': 'வலது -1',
        'right_plus': 'வலது +1',
        'start': 'நேரத்தைத் தொடங்கு',
        'pause': 'நேரத்தை இடைநிறுத்து',
        'reset_clock': 'நேரத்தை மீட்டமை',
        'record': 'ஆட்டத்தைப் பதிவு செய்',
        'settings': 'போட்டி அமைப்புகள்',
        'instructions': 'வழிமுறைகள்',
        'language': 'மொழி',
        'about': 'பற்றி',
        'left_name': 'இடது அணியின் பெயர்',
        'right_name': 'வலது அணியின் பெயர்',
        'match_title': 'போட்டியின் பெயர்',
        'current_game': 'நடப்பு ஆட்டம்',
        'wins': 'வென்ற ஆட்டங்கள்',
        'game': 'ஆட்டம் {game}',
        'ok': 'சரி',
        'cancel': 'ரத்து',
        'yes': 'ஆம்',
        'no': 'இல்லை',
        'tied': 'புள்ளிகள் சமம். வெற்றியாளரைப் பதிவு செய்ய முடியாது.',
        'confirm': '{winner} ஐ ஆட்டம் {game} இன் வெற்றியாளராகப் பதிவு செய்யவா?\nபுள்ளிகள்: {score}\nஒரு வெற்றி சேரும், புள்ளிகள் பூஜ்ஜியமாகும், அடுத்த ஆட்டம் தொடங்கும்.',
        'invalid': 'பெயர், நேர்மறை ஆட்ட எண் மற்றும் எதிர்மறையல்லாத வெற்றி எண்ணிக்கையை உள்ளிடவும்.',
        'display_settings': 'திரை அமைப்புகள்',
        'display_error': 'Windows திரை அமைப்புகளைச் சரிபார்க்கவும்.',
        'direction': 'இடது வலது நடுவர் திரையின் அடிப்படையில்.',
        'single': 'ஒற்றைத் திரை முறை',
        'help': 'மடிக்கணினியை வெளிப்புறத் திரை அல்லது தொலைக்காட்சியுடன் இணைத்து Windows இல் Extend என்பதைத் தேர்ந்தெடுக்கவும்.\nநடுவர் மற்றும் பார்வையாளர் புள்ளிகள் எதிர் வரிசையில் ஒரே நேரத்தில் தெரியும்.',
        'shortcuts': 'விசைப்பலகை குறுக்குவழிகள்',
        'developer': 'Whisker உருவாக்கியது',
        'email': 'மின்னஞ்சல்',
        'free': 'இந்த மென்பொருள் இலவசம்.',
        'rights': 'அனைத்து உரிமைகளும் பாதுகாக்கப்பட்டவை.',
        'default_left': 'சென்னை',
        'default_right': 'மதுரை',
        'default_title': 'பள்ளிகளுக்கிடையிலான போட்டி',
        'exit_fullscreen': 'முழுத் திரையிலிருந்து வெளியேறு',
        'confirm_language': 'மொழியை {language} ஆக மாற்றவா?',
        'team_color': 'அணிப் பலகையின் நிறம்',
        'browse_image': 'படத்தைத் தேர்ந்தெடு…',
        'remove_image': 'படத்தை நீக்கு',
        'image_hint': 'குறைந்தது 1920 × 1600 பிக்சல்கள் மற்றும் 6:5 விகிதமுள்ள படத்தைத் தேர்ந்தெடுக்கவும்.',
        'image_error': 'படத்தைத் திறக்க முடியவில்லை.',
        'announce_final': 'இறுதி வெற்றியாளரை அறிவி',
        'final_confirm': 'போட்டியை முடித்து இறுதி வெற்றியாளரை அறிவிக்கவா?',
        'final_pending': 'நடப்பு ஆட்டம் முதலில் பதிவு செய்யப்படும்.',
        'final_tied': 'வென்ற ஆட்டங்கள் சமம். இறுதி வெற்றியாளரைத் தீர்மானிக்க முடியாது.',
        'final_result': 'போட்டி முடிவு',
        'champion': 'சாம்பியன்',
        'close_result': 'முடிவை மூடு'},
 'si': {'control': 'විනිසුරු පාලනය',
        'audience': 'ප්\u200dරේක්ෂක තිරය',
        'left_plus': 'වම +1',
        'left_minus': 'වම -1',
        'swap': 'පැති මාරු කරන්න',
        'reset': 'ලකුණු යළි සකසන්න',
        'edit_names': 'කණ්ඩායම් සංස්කරණය',
        'fullscreen': 'පූර්ණ තිරය',
        'right_minus': 'දකුණ -1',
        'right_plus': 'දකුණ +1',
        'start': 'වේලාව අරඹන්න',
        'pause': 'වේලාව නවතන්න',
        'reset_clock': 'වේලාව යළි සකසන්න',
        'record': 'වටය සටහන් කරන්න',
        'settings': 'තරග සැකසුම්',
        'instructions': 'උපදෙස්',
        'language': 'භාෂාව',
        'about': 'පිළිබඳ',
        'left_name': 'වම් කණ්ඩායමේ නම',
        'right_name': 'දකුණු කණ්ඩායමේ නම',
        'match_title': 'තරග නම',
        'current_game': 'වත්මන් වටය',
        'wins': 'දිනූ වට',
        'game': 'වටය {game}',
        'ok': 'හරි',
        'cancel': 'අවලංගු',
        'yes': 'ඔව්',
        'no': 'නැහැ',
        'tied': 'ලකුණු සමානයි. ජයග්\u200dරාහකයෙකු සටහන් කළ නොහැක.',
        'confirm': '{winner} වටය {game} හි ජයග්\u200dරාහකයා ලෙස සටහන් කරන්නද?\nලකුණු: {score}\nඑක් ජයක් එක් කර ලකුණු ශූන්\u200dය කර ඊළඟ වටය අරඹයි.',
        'invalid': 'නම, ධන වට අංකය සහ ඍණ නොවන ජය ගණන ඇතුළත් කරන්න.',
        'display_settings': 'තිර සැකසුම්',
        'display_error': 'Windows තිර සැකසුම් පරීක්ෂා කරන්න.',
        'direction': 'වම දකුණ විනිසුරු තිරයට අනුවය.',
        'single': 'තනි තිර මාදිලිය',
        'help': 'ලැප්ටොප් එක බාහිර මොනිටරයකට හෝ රූපවාහිනියකට සම්බන්ධ කර Windows හි Extend තෝරන්න.\nවිනිසුරු හා ප්\u200dරේක්ෂක ලකුණු ප්\u200dරතිවිරුද්ධ පිළිවෙළින් එකවර දිස්වේ.',
        'shortcuts': 'යතුරුපුවරු කෙටිමං',
        'developer': 'Whisker විසින් නිපදවන ලදී',
        'email': 'විද්\u200dයුත් තැපෑල',
        'free': 'මෙම මෘදුකාංගය නොමිලේය.',
        'rights': 'සියලු හිමිකම් ඇවිරිණි.',
        'default_left': 'කොළඹ',
        'default_right': 'මහනුවර',
        'default_title': 'අන්තර් පාසල් තරගය',
        'exit_fullscreen': 'පූර්ණ තිරයෙන් පිටවන්න',
        'confirm_language': 'භාෂාව {language} වෙත මාරු කරන්නද?',
        'team_color': 'කණ්ඩායම් පුවරුවේ වර්ණය',
        'browse_image': 'පින්තූරය තෝරන්න…',
        'remove_image': 'පින්තූරය ඉවත් කරන්න',
        'image_hint': 'අවම 1920 × 1600 පික්සල සහ 6:5 අනුපාතයේ පින්තූරයක් තෝරන්න.',
        'image_error': 'පින්තූරය විවෘත කළ නොහැක.',
        'announce_final': 'අවසන් ජයග්\u200dරාහකයා නිවේදනය',
        'final_confirm': 'තරගය නිමා කර අවසන් ජයග්\u200dරාහකයා නිවේදනය කරන්නද?',
        'final_pending': 'වත්මන් වටය මුලින් සටහන් වේ.',
        'final_tied': 'දිනූ වට සමානයි. අවසන් ජයග්\u200dරාහකයා තීරණය කළ නොහැක.',
        'final_result': 'තරග ප්\u200dරතිඵලය',
        'champion': 'ශූරයා',
        'close_result': 'ප්\u200dරතිඵලය වසන්න'},
 'hy': {'control': 'Մրցավարի կառավարում',
        'audience': 'Հանդիսատեսի էկրան',
        'left_plus': 'Ձախ +1',
        'left_minus': 'Ձախ -1',
        'swap': 'Փոխել կողմերը',
        'reset': 'Զրոյացնել հաշիվը',
        'edit_names': 'Խմբագրել թիմերը',
        'fullscreen': 'Լիաէկրան',
        'right_minus': 'Աջ -1',
        'right_plus': 'Աջ +1',
        'start': 'Սկսել ժամանակաչափը',
        'pause': 'Դադարեցնել ժամանակաչափը',
        'reset_clock': 'Զրոյացնել ժամանակաչափը',
        'record': 'Գրանցել խաղը',
        'settings': 'Մրցման կարգավորումներ',
        'instructions': 'Հրահանգներ',
        'language': 'Լեզու',
        'about': 'Ծրագրի մասին',
        'left_name': 'Ձախ թիմի անունը',
        'right_name': 'Աջ թիմի անունը',
        'match_title': 'Մրցման անունը',
        'current_game': 'Ընթացիկ խաղ',
        'wins': 'Հաղթած խաղեր',
        'game': 'Խաղ {game}',
        'ok': 'Լավ',
        'cancel': 'Չեղարկել',
        'yes': 'Այո',
        'no': 'Ոչ',
        'tied': 'Հաշիվը հավասար է։ Հաղթող գրանցել հնարավոր չէ։',
        'confirm': 'Գրանցե՞լ {winner} թիմին որպես {game} խաղի հաղթող։\nՀաշիվ՝ {score}\nԱվելանում է մեկ հաղթանակ, հաշիվը զրոյանում է և սկսվում է հաջորդ խաղը։',
        'invalid': 'Մուտքագրեք անուն, դրական խաղի համար և ոչ բացասական հաղթանակների թիվ։',
        'display_settings': 'Էկրանի կարգավորումներ',
        'display_error': 'Ստուգեք Windows-ի էկրանի կարգավորումները։',
        'direction': 'Ձախն ու աջը ըստ մրցավարի էկրանի են։',
        'single': 'Մեկ էկրանի ռեժիմ',
        'help': 'Միացրեք նոութբուքը արտաքին էկրանին կամ հեռուստացույցին և Windows-ում ընտրեք Extend։\nՄրցավարի և հանդիսատեսի հաշիվները հակառակ դասավորությամբ միաժամանակ են երևում։',
        'shortcuts': 'Ստեղնաշարի դյուրանցումներ',
        'developer': 'Մշակվել է Whisker-ի կողմից',
        'email': 'Էլ․ փոստ',
        'free': 'Ծրագիրն անվճար է։',
        'rights': 'Բոլոր իրավունքները պահպանված են։',
        'default_left': 'Երևան',
        'default_right': 'Գյումրի',
        'default_title': 'Միջդպրոցական մրցույթ',
        'exit_fullscreen': 'Դուրս գալ լիաէկրանից',
        'confirm_language': 'Փոխե՞լ լեզուն՝ {language}։',
        'team_color': 'Թիմի վահանակի գույնը',
        'browse_image': 'Ընտրել պատկեր…',
        'remove_image': 'Հեռացնել պատկերը',
        'image_hint': 'Ընտրեք առնվազն 1920 × 1600 պիքսել և 6:5 հարաբերակցությամբ պատկեր։',
        'image_error': 'Պատկերը չի բացվում։',
        'announce_final': 'Հայտարարել վերջնական հաղթողին',
        'final_confirm': 'Ավարտե՞լ մրցումը և հայտարարել վերջնական հաղթողին։',
        'final_pending': 'Նախ կգրանցվի ընթացիկ խաղը։',
        'final_tied': 'Հաղթած խաղերի թիվը հավասար է։ Վերջնական հաղթող չկա։',
        'final_result': 'Մրցման արդյունք',
        'champion': 'Չեմպիոն',
        'close_result': 'Փակել արդյունքը'},
 'ka': {'control': 'მსაჯის მართვა',
        'audience': 'მაყურებლის ეკრანი',
        'left_plus': 'მარცხნივ +1',
        'left_minus': 'მარცხნივ -1',
        'swap': 'მხარეების გაცვლა',
        'reset': 'ქულების განულება',
        'edit_names': 'გუნდების შეცვლა',
        'fullscreen': 'სრული ეკრანი',
        'right_minus': 'მარჯვნივ -1',
        'right_plus': 'მარჯვნივ +1',
        'start': 'ტაიმერის დაწყება',
        'pause': 'ტაიმერის შეჩერება',
        'reset_clock': 'ტაიმერის განულება',
        'record': 'თამაშის ჩაწერა',
        'settings': 'მატჩის პარამეტრები',
        'instructions': 'ინსტრუქცია',
        'language': 'ენა',
        'about': 'პროგრამის შესახებ',
        'left_name': 'მარცხენა გუნდის სახელი',
        'right_name': 'მარჯვენა გუნდის სახელი',
        'match_title': 'მატჩის სახელი',
        'current_game': 'მიმდინარე თამაში',
        'wins': 'მოგებული თამაშები',
        'game': 'თამაში {game}',
        'ok': 'კარგი',
        'cancel': 'გაუქმება',
        'yes': 'დიახ',
        'no': 'არა',
        'tied': 'ქულები თანაბარია. გამარჯვებულის ჩაწერა შეუძლებელია.',
        'confirm': 'ჩაიწეროს {winner} როგორც {game} თამაშის გამარჯვებული?\nქულები: {score}\nემატება ერთი მოგება, ქულები ნულდება და იწყება შემდეგი თამაში.',
        'invalid': 'შეიყვანეთ სახელი, დადებითი თამაშის ნომერი და არაუარყოფითი მოგებების რაოდენობა.',
        'display_settings': 'ეკრანის პარამეტრები',
        'display_error': 'შეამოწმეთ Windows-ის ეკრანის პარამეტრები.',
        'direction': 'მარცხენა და მარჯვენა მსაჯის ეკრანზეა მითითებული.',
        'single': 'ერთი ეკრანის რეჟიმი',
        'help': 'შეაერთეთ ლეპტოპი გარე მონიტორთან ან ტელევიზორთან და Windows-ში აირჩიეთ Extend.\nმსაჯისა და მაყურებლის ქულები საპირისპირო რიგით ერთდროულად ჩანს.',
        'shortcuts': 'კლავიატურის მალსახმობები',
        'developer': 'შექმნილია Whisker-ის მიერ',
        'email': 'ელფოსტა',
        'free': 'პროგრამა უფასოა.',
        'rights': 'ყველა უფლება დაცულია.',
        'default_left': 'თბილისი',
        'default_right': 'ქუთაისი',
        'default_title': 'სასკოლათაშორისო შეჯიბრი',
        'exit_fullscreen': 'სრული ეკრანიდან გამოსვლა',
        'confirm_language': 'შეიცვალოს ენა {language}-ზე?',
        'team_color': 'გუნდის პანელის ფერი',
        'browse_image': 'სურათის არჩევა…',
        'remove_image': 'სურათის მოცილება',
        'image_hint': 'აირჩიეთ სულ მცირე 1920 × 1600 პიქსელისა და 6:5 თანაფარდობის სურათი.',
        'image_error': 'სურათი ვერ იხსნება.',
        'announce_final': 'საბოლოო გამარჯვებულის გამოცხადება',
        'final_confirm': 'დასრულდეს მატჩი და გამოცხადდეს გამარჯვებული?',
        'final_pending': 'ჯერ მიმდინარე თამაში ჩაიწერება.',
        'final_tied': 'მოგებების რაოდენობა თანაბარია. საბოლოო გამარჯვებული ვერ განისაზღვრება.',
        'final_result': 'მატჩის შედეგი',
        'champion': 'ჩემპიონი',
        'close_result': 'შედეგის დახურვა'},
 'ckb': {'control': 'کۆنترۆڵی ناوبژیوان',
         'audience': 'شاشەی بینەران',
         'left_plus': 'چەپ +1',
         'left_minus': 'چەپ -1',
         'swap': 'گۆڕینی لاکان',
         'reset': 'سفرکردنەوەی خاڵ',
         'edit_names': 'دەستکاریکردنی تیمەکان',
         'fullscreen': 'شاشەی تەواو',
         'right_minus': 'ڕاست -1',
         'right_plus': 'ڕاست +1',
         'start': 'دەستپێکردنی کاتژمێر',
         'pause': 'وەستاندنی کاتژمێر',
         'reset_clock': 'ڕێکخستنەوەی کاتژمێر',
         'record': 'تۆمارکردنی یاری',
         'settings': 'ڕێکخستنەکانی پێشبڕکێ',
         'instructions': 'ڕێنمایی',
         'language': 'زمان',
         'about': 'دەربارە',
         'left_name': 'ناوی تیمی چەپ',
         'right_name': 'ناوی تیمی ڕاست',
         'match_title': 'ناوی پێشبڕکێ',
         'current_game': 'یاریی ئێستا',
         'wins': 'یارییە بردراوەکان',
         'game': 'یاری {game}',
         'ok': 'باشە',
         'cancel': 'هەڵوەشاندنەوە',
         'yes': 'بەڵێ',
         'no': 'نەخێر',
         'tied': 'خاڵەکان یەکسانن. براوە تۆمار ناکرێت.',
         'confirm': '{winner} وەک براوەی یاری {game} تۆمار بکرێت؟\nخاڵ: {score}\nیەک بردن زیاد دەکرێت، خاڵەکان سفر دەبن و یاریی داهاتوو دەست پێ دەکات.',
         'invalid': 'ناونیشان، ژمارەی ئەرێنی یاری و ژمارەی نانەرێنی بردن داخڵ بکە.',
         'display_settings': 'ڕێکخستنی شاشە',
         'display_error': 'ڕێکخستنی شاشەی Windows بپشکنە.',
         'direction': 'چەپ و ڕاست بەپێی شاشەی ناوبژیوانە.',
         'single': 'دۆخی یەک شاشە',
         'help': 'لاپتۆپ بە شاشەی دەرەکی یان تەلەفزیۆن ببەستەوە و لە Windows هەڵبژاردەی Extend هەڵبژێرە.\nخاڵەکانی ناوبژیوان و بینەران بە ڕیزبەندی پێچەوانە هاوکات پیشان دەدرێن.',
         'shortcuts': 'کورتەڕێکانی تەختەکلیل',
         'developer': 'لە لایەن Whisker پەرەپێدراوە',
         'email': 'ئیمەیڵ',
         'free': 'ئەم نەرمەکاڵایە بەخۆڕاییە.',
         'rights': 'هەموو مافەکان پارێزراون.',
         'default_left': 'هەولێر',
         'default_right': 'سلێمانی',
         'default_title': 'پێشبڕکێی نێوان قوتابخانەکان',
         'exit_fullscreen': 'دەرچوون لە شاشەی تەواو',
         'confirm_language': 'زمان بگۆڕدرێت بۆ {language}؟',
         'team_color': 'ڕەنگی پانێڵی تیم',
         'browse_image': 'وێنە هەڵبژێرە…',
         'remove_image': 'وێنە بسڕەوە',
         'image_hint': 'وێنەیەک بە لانیکەم 1920 × 1600 پیکسڵ و ڕێژەی 6:5 هەڵبژێرە.',
         'image_error': 'وێنە ناکرێتەوە.',
         'announce_final': 'ڕاگەیاندنی براوەی کۆتایی',
         'final_confirm': 'پێشبڕکێ کۆتایی پێ بێت و براوە ڕابگەیەنرێت؟',
         'final_pending': 'یاریی ئێستا سەرەتا تۆمار دەکرێت.',
         'final_tied': 'ژمارەی بردن یەکسانە. براوەی کۆتایی دیاری ناکرێت.',
         'final_result': 'ئەنجامی پێشبڕکێ',
         'champion': 'پاڵەوان',
         'close_result': 'داخستنی ئەنجام'},
 'he': {'control': 'בקרת שופט',
        'audience': 'תצוגת קהל',
        'left_plus': 'שמאל +1',
        'left_minus': 'שמאל -1',
        'swap': 'החלפת צדדים',
        'reset': 'איפוס ניקוד',
        'edit_names': 'עריכת קבוצות',
        'fullscreen': 'מסך מלא',
        'right_minus': 'ימין -1',
        'right_plus': 'ימין +1',
        'start': 'הפעלת שעון',
        'pause': 'השהיית שעון',
        'reset_clock': 'איפוס שעון',
        'record': 'רישום משחקון',
        'settings': 'הגדרות משחק',
        'instructions': 'הוראות',
        'language': 'שפה',
        'about': 'אודות',
        'left_name': 'שם הקבוצה משמאל',
        'right_name': 'שם הקבוצה מימין',
        'match_title': 'שם המשחק',
        'current_game': 'משחקון נוכחי',
        'wins': 'משחקונים שנוצחו',
        'game': 'משחקון {game}',
        'ok': 'אישור',
        'cancel': 'ביטול',
        'yes': 'כן',
        'no': 'לא',
        'tied': 'התוצאה שווה. לא ניתן לרשום מנצח.',
        'confirm': 'לרשום את {winner} כמנצחת במשחקון {game}?\nניקוד: {score}\nיתווסף ניצחון, הניקוד יתאפס והמשחקון הבא יתחיל.',
        'invalid': 'הזן שם, מספר משחקון חיובי ומספר ניצחונות שאינו שלילי.',
        'display_settings': 'הגדרות תצוגה',
        'display_error': 'בדוק את הגדרות התצוגה ב-Windows.',
        'direction': 'שמאל וימין מתייחסים למסך השופט.',
        'single': 'מצב מסך יחיד',
        'help': 'חבר מחשב נייד למסך חיצוני או לטלוויזיה ובחר Extend ב-Windows.\nניקוד השופט והקהל מוצג בסדר הפוך ומסונכרן בזמן אמת.',
        'shortcuts': 'קיצורי מקלדת',
        'developer': 'פותח על ידי Whisker',
        'email': 'דוא״ל',
        'free': 'התוכנה ניתנת בחינם.',
        'rights': 'כל הזכויות שמורות.',
        'default_left': 'תל אביב',
        'default_right': 'חיפה',
        'default_title': 'תחרות בין בתי ספר',
        'exit_fullscreen': 'יציאה ממסך מלא',
        'confirm_language': 'להחליף שפה ל-{language}?',
        'team_color': 'צבע לוח הקבוצה',
        'browse_image': 'בחירת תמונה…',
        'remove_image': 'הסרת תמונה',
        'image_hint': 'בחר תמונה בגודל 1920 × 1600 פיקסלים לפחות וביחס 6:5.',
        'image_error': 'לא ניתן לפתוח את התמונה.',
        'announce_final': 'הכרזה על המנצח הסופי',
        'final_confirm': 'לסיים את המשחק ולהכריז על המנצח הסופי?',
        'final_pending': 'המשחקון הנוכחי יירשם תחילה.',
        'final_tied': 'מספר הניצחונות שווה. לא ניתן לקבוע מנצח סופי.',
        'final_result': 'תוצאת המשחק',
        'champion': 'אלוף',
        'close_result': 'סגירת תוצאה'},
 'uk': {'control': 'Керування судді',
        'audience': 'Екран глядачів',
        'left_plus': 'Ліворуч +1',
        'left_minus': 'Ліворуч -1',
        'swap': 'Поміняти сторони',
        'reset': 'Скинути рахунок',
        'edit_names': 'Редагувати команди',
        'fullscreen': 'Повний екран',
        'right_minus': 'Праворуч -1',
        'right_plus': 'Праворуч +1',
        'start': 'Запустити таймер',
        'pause': 'Призупинити таймер',
        'reset_clock': 'Скинути таймер',
        'record': 'Записати партію',
        'settings': 'Налаштування матчу',
        'instructions': 'Інструкція',
        'language': 'Мова',
        'about': 'Про програму',
        'left_name': 'Назва лівої команди',
        'right_name': 'Назва правої команди',
        'match_title': 'Назва матчу',
        'current_game': 'Поточна партія',
        'wins': 'Виграні партії',
        'game': 'Партія {game}',
        'ok': 'ОК',
        'cancel': 'Скасувати',
        'yes': 'Так',
        'no': 'Ні',
        'tied': 'Рахунок рівний. Переможця записати неможливо.',
        'confirm': 'Записати {winner} як переможця партії {game}?\nРахунок: {score}\nДодається одна перемога, рахунок скидається і починається наступна партія.',
        'invalid': 'Введіть назву, додатний номер партії та невід’ємну кількість перемог.',
        'display_settings': 'Налаштування екрана',
        'display_error': 'Перевірте налаштування екрана Windows.',
        'direction': 'Ліворуч і праворуч відносно екрана судді.',
        'single': 'Режим одного екрана',
        'help': 'Під’єднайте ноутбук до зовнішнього монітора або телевізора та виберіть Extend у Windows.\nРахунок судді й глядачів відображається у зворотному порядку синхронно.',
        'shortcuts': 'Клавіатурні скорочення',
        'developer': 'Розроблено Whisker',
        'email': 'Електронна пошта',
        'free': 'Ця програма безкоштовна.',
        'rights': 'Усі права захищено.',
        'default_left': 'Київ',
        'default_right': 'Львів',
        'default_title': 'Міжшкільні змагання',
        'exit_fullscreen': 'Вийти з повного екрана',
        'confirm_language': 'Змінити мову на {language}?',
        'team_color': 'Колір панелі команди',
        'browse_image': 'Вибрати зображення…',
        'remove_image': 'Видалити зображення',
        'image_hint': 'Виберіть зображення щонайменше 1920 × 1600 пікселів зі співвідношенням 6:5.',
        'image_error': 'Не вдалося відкрити зображення.',
        'announce_final': 'Оголосити остаточного переможця',
        'final_confirm': 'Завершити матч і оголосити переможця?',
        'final_pending': 'Поточну партію буде записано першою.',
        'final_tied': 'Кількість виграних партій однакова. Переможця визначити неможливо.',
        'final_result': 'Результат матчу',
        'champion': 'Чемпіон',
        'close_result': 'Закрити результат'},
 'pl': {'control': 'Panel sędziego',
        'audience': 'Ekran widowni',
        'left_plus': 'Lewo +1',
        'left_minus': 'Lewo -1',
        'swap': 'Zamień strony',
        'reset': 'Zeruj wynik',
        'edit_names': 'Edytuj drużyny',
        'fullscreen': 'Pełny ekran',
        'right_minus': 'Prawo -1',
        'right_plus': 'Prawo +1',
        'start': 'Uruchom zegar',
        'pause': 'Wstrzymaj zegar',
        'reset_clock': 'Zeruj zegar',
        'record': 'Zapisz partię',
        'settings': 'Ustawienia meczu',
        'instructions': 'Instrukcje',
        'language': 'Język',
        'about': 'O programie',
        'left_name': 'Nazwa lewej drużyny',
        'right_name': 'Nazwa prawej drużyny',
        'match_title': 'Nazwa meczu',
        'current_game': 'Bieżąca partia',
        'wins': 'Wygrane partie',
        'game': 'Partia {game}',
        'ok': 'OK',
        'cancel': 'Anuluj',
        'yes': 'Tak',
        'no': 'Nie',
        'tied': 'Remis. Nie można zapisać zwycięzcy.',
        'confirm': 'Zapisać {winner} jako zwycięzcę partii {game}?\nWynik: {score}\nDodana zostanie wygrana, wynik się wyzeruje i rozpocznie się kolejna partia.',
        'invalid': 'Wprowadź nazwę, dodatni numer partii i nieujemną liczbę wygranych.',
        'display_settings': 'Ustawienia ekranu',
        'display_error': 'Sprawdź ustawienia ekranu Windows.',
        'direction': 'Lewa i prawa strona dotyczą ekranu sędziego.',
        'single': 'Tryb jednego ekranu',
        'help': 'Podłącz laptop do zewnętrznego monitora lub TV i wybierz Rozszerz (Extend) w Windows.\nWyniki sędziego i widowni są odwrócone i synchronizowane na bieżąco.',
        'shortcuts': 'Skróty klawiaturowe',
        'developer': 'Opracowane przez Whisker',
        'email': 'E-mail',
        'free': 'Oprogramowanie jest bezpłatne.',
        'rights': 'Wszelkie prawa zastrzeżone.',
        'default_left': 'Warszawa',
        'default_right': 'Kraków',
        'default_title': 'Zawody międzyszkolne',
        'exit_fullscreen': 'Opuść pełny ekran',
        'confirm_language': 'Zmienić język na {language}?',
        'team_color': 'Kolor panelu drużyny',
        'browse_image': 'Wybierz obraz…',
        'remove_image': 'Usuń obraz',
        'image_hint': 'Wybierz obraz o rozdzielczości co najmniej 1920 × 1600 pikseli i proporcjach 6:5.',
        'image_error': 'Nie można otworzyć obrazu.',
        'announce_final': 'Ogłoś zwycięzcę końcowego',
        'final_confirm': 'Zakończyć mecz i ogłosić zwycięzcę?',
        'final_pending': 'Bieżąca partia zostanie zapisana najpierw.',
        'final_tied': 'Liczba wygranych partii jest równa. Nie można ustalić zwycięzcy.',
        'final_result': 'Wynik meczu',
        'champion': 'Mistrz',
        'close_result': 'Zamknij wynik'},
 'cs': {'control': 'Ovládání rozhodčího',
        'audience': 'Obrazovka diváků',
        'left_plus': 'Vlevo +1',
        'left_minus': 'Vlevo -1',
        'swap': 'Vyměnit strany',
        'reset': 'Vynulovat skóre',
        'edit_names': 'Upravit týmy',
        'fullscreen': 'Celá obrazovka',
        'right_minus': 'Vpravo -1',
        'right_plus': 'Vpravo +1',
        'start': 'Spustit časomíru',
        'pause': 'Pozastavit časomíru',
        'reset_clock': 'Vynulovat časomíru',
        'record': 'Zapsat set',
        'settings': 'Nastavení zápasu',
        'instructions': 'Návod',
        'language': 'Jazyk',
        'about': 'O programu',
        'left_name': 'Název levého týmu',
        'right_name': 'Název pravého týmu',
        'match_title': 'Název zápasu',
        'current_game': 'Aktuální set',
        'wins': 'Vyhrané sety',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Zrušit',
        'yes': 'Ano',
        'no': 'Ne',
        'tied': 'Skóre je nerozhodné. Vítěze nelze zapsat.',
        'confirm': 'Zapsat {winner} jako vítěze setu {game}?\nSkóre: {score}\nPřidá se výhra, skóre se vynuluje a začne další set.',
        'invalid': 'Zadejte název, kladné číslo setu a nezáporné počty výher.',
        'display_settings': 'Nastavení obrazovky',
        'display_error': 'Zkontrolujte nastavení obrazovky Windows.',
        'direction': 'Levá a pravá strana odpovídají obrazovce rozhodčího.',
        'single': 'Režim jedné obrazovky',
        'help': 'Připojte notebook k externímu monitoru nebo TV a ve Windows zvolte Rozšířit (Extend).\nSkóre rozhodčího a diváků je zobrazeno obráceně a synchronizováno v reálném čase.',
        'shortcuts': 'Klávesové zkratky',
        'developer': 'Vyvinul Whisker',
        'email': 'E-mail',
        'free': 'Tento software je zdarma.',
        'rights': 'Všechna práva vyhrazena.',
        'default_left': 'Praha',
        'default_right': 'Brno',
        'default_title': 'Meziškolní soutěž',
        'exit_fullscreen': 'Opustit celou obrazovku',
        'confirm_language': 'Změnit jazyk na {language}?',
        'team_color': 'Barva panelu týmu',
        'browse_image': 'Vybrat obrázek…',
        'remove_image': 'Odstranit obrázek',
        'image_hint': 'Vyberte obrázek alespoň 1920 × 1600 pixelů s poměrem stran 6:5.',
        'image_error': 'Obrázek nelze otevřít.',
        'announce_final': 'Oznámit konečného vítěze',
        'final_confirm': 'Ukončit zápas a oznámit vítěze?',
        'final_pending': 'Nejprve bude zapsán aktuální set.',
        'final_tied': 'Počet vyhraných setů je stejný. Vítěze nelze určit.',
        'final_result': 'Výsledek zápasu',
        'champion': 'Šampion',
        'close_result': 'Zavřít výsledek'},
 'sk': {'control': 'Ovládanie rozhodcu',
        'audience': 'Obrazovka divákov',
        'left_plus': 'Vľavo +1',
        'left_minus': 'Vľavo -1',
        'swap': 'Vymeniť strany',
        'reset': 'Vynulovať skóre',
        'edit_names': 'Upraviť tímy',
        'fullscreen': 'Celá obrazovka',
        'right_minus': 'Vpravo -1',
        'right_plus': 'Vpravo +1',
        'start': 'Spustiť časovač',
        'pause': 'Pozastaviť časovač',
        'reset_clock': 'Vynulovať časovač',
        'record': 'Zapísať set',
        'settings': 'Nastavenia zápasu',
        'instructions': 'Pokyny',
        'language': 'Jazyk',
        'about': 'O programe',
        'left_name': 'Názov ľavého tímu',
        'right_name': 'Názov pravého tímu',
        'match_title': 'Názov zápasu',
        'current_game': 'Aktuálny set',
        'wins': 'Vyhrané sety',
        'game': 'Set {game}',
        'ok': 'OK',
        'cancel': 'Zrušiť',
        'yes': 'Áno',
        'no': 'Nie',
        'tied': 'Skóre je nerozhodné. Víťaza nemožno zapísať.',
        'confirm': 'Zapísať {winner} ako víťaza setu {game}?\nSkóre: {score}\nPridá sa výhra, skóre sa vynuluje a začne ďalší set.',
        'invalid': 'Zadajte názov, kladné číslo setu a nezáporný počet výhier.',
        'display_settings': 'Nastavenia obrazovky',
        'display_error': 'Skontrolujte nastavenia obrazovky Windows.',
        'direction': 'Ľavá a pravá strana sa vzťahujú na obrazovku rozhodcu.',
        'single': 'Režim jednej obrazovky',
        'help': 'Pripojte notebook k externému monitoru alebo TV a vo Windows vyberte Rozšíriť (Extend).\nSkóre rozhodcu a divákov je obrátené a synchronizované v reálnom čase.',
        'shortcuts': 'Klávesové skratky',
        'developer': 'Vyvinul Whisker',
        'email': 'E-mail',
        'free': 'Tento softvér je zadarmo.',
        'rights': 'Všetky práva vyhradené.',
        'default_left': 'Bratislava',
        'default_right': 'Košice',
        'default_title': 'Medziškolská súťaž',
        'exit_fullscreen': 'Opustiť celú obrazovku',
        'confirm_language': 'Zmeniť jazyk na {language}?',
        'team_color': 'Farba panela tímu',
        'browse_image': 'Vybrať obrázok…',
        'remove_image': 'Odstrániť obrázok',
        'image_hint': 'Vyberte obrázok aspoň 1920 × 1600 pixelov s pomerom strán 6:5.',
        'image_error': 'Obrázok nemožno otvoriť.',
        'announce_final': 'Oznámiť konečného víťaza',
        'final_confirm': 'Ukončiť zápas a oznámiť víťaza?',
        'final_pending': 'Najprv sa zapíše aktuálny set.',
        'final_tied': 'Počet vyhraných setov je rovnaký. Víťaza nemožno určiť.',
        'final_result': 'Výsledok zápasu',
        'champion': 'Šampión',
        'close_result': 'Zavrieť výsledok'},
 'hu': {'control': 'Játékvezetői vezérlés',
        'audience': 'Nézői kijelző',
        'left_plus': 'Bal +1',
        'left_minus': 'Bal -1',
        'swap': 'Oldalcsere',
        'reset': 'Pontok nullázása',
        'edit_names': 'Csapatok szerkesztése',
        'fullscreen': 'Teljes képernyő',
        'right_minus': 'Jobb -1',
        'right_plus': 'Jobb +1',
        'start': 'Időmérő indítása',
        'pause': 'Időmérő szüneteltetése',
        'reset_clock': 'Időmérő nullázása',
        'record': 'Játszma rögzítése',
        'settings': 'Mérkőzés beállításai',
        'instructions': 'Útmutató',
        'language': 'Nyelv',
        'about': 'Névjegy',
        'left_name': 'Bal csapat neve',
        'right_name': 'Jobb csapat neve',
        'match_title': 'Mérkőzés neve',
        'current_game': 'Aktuális játszma',
        'wins': 'Megnyert játszmák',
        'game': '{game}. játszma',
        'ok': 'OK',
        'cancel': 'Mégse',
        'yes': 'Igen',
        'no': 'Nem',
        'tied': 'Döntetlen állás. Nem rögzíthető győztes.',
        'confirm': 'Rögzíti {winner} csapatot a(z) {game}. játszma győzteseként?\nÁllás: {score}\nEgy győzelem hozzáadódik, a pontok nullázódnak, és kezdődik a következő játszma.',
        'invalid': 'Adjon meg nevet, pozitív játszmaszámot és nem negatív győzelmi számot.',
        'display_settings': 'Kijelzőbeállítások',
        'display_error': 'Ellenőrizze a Windows kijelzőbeállításait.',
        'direction': 'A bal és jobb oldal a játékvezető képernyője szerint értendő.',
        'single': 'Egyképernyős mód',
        'help': 'Csatlakoztassa a laptopot külső monitorhoz vagy TV-hez, és a Windowsban válassza a Kiterjesztés (Extend) módot.\nA két kijelzőn a pontok fordított sorrendben, szinkronban jelennek meg.',
        'shortcuts': 'Billentyűparancsok',
        'developer': 'Fejlesztette: Whisker',
        'email': 'E-mail',
        'free': 'A szoftver ingyenes.',
        'rights': 'Minden jog fenntartva.',
        'default_left': 'Budapest',
        'default_right': 'Debrecen',
        'default_title': 'Iskolák közötti verseny',
        'exit_fullscreen': 'Kilépés a teljes képernyőről',
        'confirm_language': 'Nyelv váltása erre: {language}?',
        'team_color': 'Csapatpanel színe',
        'browse_image': 'Kép kiválasztása…',
        'remove_image': 'Kép eltávolítása',
        'image_hint': 'Legalább 1920 × 1600 képpontos, 6:5 képarányú képet válasszon.',
        'image_error': 'A kép nem nyitható meg.',
        'announce_final': 'Végső győztes kihirdetése',
        'final_confirm': 'Befejezi a mérkőzést és kihirdeti a győztest?',
        'final_pending': 'Először az aktuális játszma kerül rögzítésre.',
        'final_tied': 'A megnyert játszmák száma egyenlő. Nincs végső győztes.',
        'final_result': 'Mérkőzés eredménye',
        'champion': 'Bajnok',
        'close_result': 'Eredmény bezárása'},
 'ro': {'control': 'Control arbitru',
        'audience': 'Ecran public',
        'left_plus': 'Stânga +1',
        'left_minus': 'Stânga -1',
        'swap': 'Schimbă părțile',
        'reset': 'Resetează scorul',
        'edit_names': 'Editează echipele',
        'fullscreen': 'Ecran complet',
        'right_minus': 'Dreapta -1',
        'right_plus': 'Dreapta +1',
        'start': 'Pornește cronometrul',
        'pause': 'Pauză cronometru',
        'reset_clock': 'Resetează cronometrul',
        'record': 'Înregistrează setul',
        'settings': 'Setări meci',
        'instructions': 'Instrucțiuni',
        'language': 'Limbă',
        'about': 'Despre',
        'left_name': 'Numele echipei din stânga',
        'right_name': 'Numele echipei din dreapta',
        'match_title': 'Numele meciului',
        'current_game': 'Setul curent',
        'wins': 'Seturi câștigate',
        'game': 'Setul {game}',
        'ok': 'OK',
        'cancel': 'Anulare',
        'yes': 'Da',
        'no': 'Nu',
        'tied': 'Scorul este egal. Nu se poate înregistra un câștigător.',
        'confirm': 'Înregistrezi {winner} drept câștigător al setului {game}?\nScor: {score}\nSe adaugă o victorie, scorul se resetează și începe setul următor.',
        'invalid': 'Introdu un nume, un număr de set pozitiv și numere de victorii nenegative.',
        'display_settings': 'Setări afișaj',
        'display_error': 'Verifică setările de afișaj Windows.',
        'direction': 'Stânga și dreapta se referă la ecranul arbitrului.',
        'single': 'Mod cu un singur ecran',
        'help': 'Conectează laptopul la un monitor extern sau TV și alege Extindere (Extend) în Windows.\nScorurile arbitrului și publicului sunt inversate și sincronizate în timp real.',
        'shortcuts': 'Comenzi rapide',
        'developer': 'Dezvoltat de Whisker',
        'email': 'E-mail',
        'free': 'Acest software este gratuit.',
        'rights': 'Toate drepturile rezervate.',
        'default_left': 'București',
        'default_right': 'Cluj-Napoca',
        'default_title': 'Competiție interșcolară',
        'exit_fullscreen': 'Ieșire din ecran complet',
        'confirm_language': 'Schimbi limba în {language}?',
        'team_color': 'Culoarea panoului echipei',
        'browse_image': 'Alege imaginea…',
        'remove_image': 'Elimină imaginea',
        'image_hint': 'Alege o imagine de cel puțin 1920 × 1600 pixeli și raport 6:5.',
        'image_error': 'Imaginea nu poate fi deschisă.',
        'announce_final': 'Anunță câștigătorul final',
        'final_confirm': 'Închei meciul și anunți câștigătorul final?',
        'final_pending': 'Setul curent va fi înregistrat mai întâi.',
        'final_tied': 'Numărul seturilor câștigate este egal. Nu se poate stabili câștigătorul final.',
        'final_result': 'Rezultatul meciului',
        'champion': 'Campion',
        'close_result': 'Închide rezultatul'},
 'bg': {'control': 'Управление на съдията',
        'audience': 'Екран за публиката',
        'left_plus': 'Ляво +1',
        'left_minus': 'Ляво -1',
        'swap': 'Размени страните',
        'reset': 'Нулирай резултата',
        'edit_names': 'Редактирай отборите',
        'fullscreen': 'Цял екран',
        'right_minus': 'Дясно -1',
        'right_plus': 'Дясно +1',
        'start': 'Стартирай таймера',
        'pause': 'Пауза на таймера',
        'reset_clock': 'Нулирай таймера',
        'record': 'Запиши гейм',
        'settings': 'Настройки на мача',
        'instructions': 'Указания',
        'language': 'Език',
        'about': 'За програмата',
        'left_name': 'Име на левия отбор',
        'right_name': 'Име на десния отбор',
        'match_title': 'Име на мача',
        'current_game': 'Текущ гейм',
        'wins': 'Спечелени геймове',
        'game': 'Гейм {game}',
        'ok': 'OK',
        'cancel': 'Отказ',
        'yes': 'Да',
        'no': 'Не',
        'tied': 'Резултатът е равен. Не може да се запише победител.',
        'confirm': 'Да се запише ли {winner} като победител в гейм {game}?\nРезултат: {score}\nДобавя се една победа, резултатът се нулира и започва следващият гейм.',
        'invalid': 'Въведете име, положителен номер на гейм и неотрицателен брой победи.',
        'display_settings': 'Настройки на екрана',
        'display_error': 'Проверете настройките на екрана в Windows.',
        'direction': 'Ляво и дясно са спрямо екрана на съдията.',
        'single': 'Режим с един екран',
        'help': 'Свържете лаптоп към външен монитор или телевизор и изберете Extend в Windows.\nРезултатите на съдията и публиката са в обратен ред и се синхронизират в реално време.',
        'shortcuts': 'Клавишни комбинации',
        'developer': 'Разработено от Whisker',
        'email': 'Имейл',
        'free': 'Този софтуер е безплатен.',
        'rights': 'Всички права запазени.',
        'default_left': 'София',
        'default_right': 'Пловдив',
        'default_title': 'Междуучилищно състезание',
        'exit_fullscreen': 'Изход от цял екран',
        'confirm_language': 'Да се смени ли езикът на {language}?',
        'team_color': 'Цвят на панела на отбора',
        'browse_image': 'Избери изображение…',
        'remove_image': 'Премахни изображението',
        'image_hint': 'Изберете изображение поне 1920 × 1600 пиксела със съотношение 6:5.',
        'image_error': 'Изображението не може да се отвори.',
        'announce_final': 'Обяви крайния победител',
        'final_confirm': 'Да се приключи ли мачът и да се обяви победителят?',
        'final_pending': 'Първо ще се запише текущият гейм.',
        'final_tied': 'Броят на спечелените геймове е равен. Не може да се определи победител.',
        'final_result': 'Резултат от мача',
        'champion': 'Шампион',
        'close_result': 'Затвори резултата'},
 'lt': {'control': 'Teisėjo valdymas',
        'audience': 'Žiūrovų ekranas',
        'left_plus': 'Kairė +1',
        'left_minus': 'Kairė -1',
        'swap': 'Sukeisti puses',
        'reset': 'Nulinti taškus',
        'edit_names': 'Redaguoti komandas',
        'fullscreen': 'Visas ekranas',
        'right_minus': 'Dešinė -1',
        'right_plus': 'Dešinė +1',
        'start': 'Paleisti laikmatį',
        'pause': 'Pristabdyti laikmatį',
        'reset_clock': 'Nulinti laikmatį',
        'record': 'Įrašyti setą',
        'settings': 'Rungtynių nustatymai',
        'instructions': 'Instrukcijos',
        'language': 'Kalba',
        'about': 'Apie',
        'left_name': 'Kairės komandos pavadinimas',
        'right_name': 'Dešinės komandos pavadinimas',
        'match_title': 'Rungtynių pavadinimas',
        'current_game': 'Dabartinis setas',
        'wins': 'Laimėti setai',
        'game': 'Setas {game}',
        'ok': 'Gerai',
        'cancel': 'Atšaukti',
        'yes': 'Taip',
        'no': 'Ne',
        'tied': 'Taškai lygūs. Nugalėtojo įrašyti negalima.',
        'confirm': 'Įrašyti {winner} kaip seto {game} nugalėtoją?\nTaškai: {score}\nPridedama pergalė, taškai nunulinami ir prasideda kitas setas.',
        'invalid': 'Įveskite pavadinimą, teigiamą seto numerį ir neneigiamą pergalių skaičių.',
        'display_settings': 'Ekrano nustatymai',
        'display_error': 'Patikrinkite Windows ekrano nustatymus.',
        'direction': 'Kairė ir dešinė pagal teisėjo ekraną.',
        'single': 'Vieno ekrano režimas',
        'help': 'Prijunkite nešiojamąjį kompiuterį prie išorinio ekrano ar TV ir Windows pasirinkite Extend.\nTeisėjo ir žiūrovų taškai rodomi atvirkščia tvarka sinchroniškai.',
        'shortcuts': 'Spartieji klavišai',
        'developer': 'Sukūrė Whisker',
        'email': 'El. paštas',
        'free': 'Ši programa nemokama.',
        'rights': 'Visos teisės saugomos.',
        'default_left': 'Vilnius',
        'default_right': 'Kaunas',
        'default_title': 'Tarpmokyklinės varžybos',
        'exit_fullscreen': 'Išeiti iš viso ekrano',
        'confirm_language': 'Keisti kalbą į {language}?',
        'team_color': 'Komandos skydelio spalva',
        'browse_image': 'Pasirinkti paveikslėlį…',
        'remove_image': 'Pašalinti paveikslėlį',
        'image_hint': 'Pasirinkite bent 1920 × 1600 pikselių vaizdą, kurio santykis 6:5.',
        'image_error': 'Nepavyksta atverti vaizdo.',
        'announce_final': 'Skelbti galutinį nugalėtoją',
        'final_confirm': 'Baigti rungtynes ir skelbti nugalėtoją?',
        'final_pending': 'Pirmiausia įrašomas dabartinis setas.',
        'final_tied': 'Laimėtų setų skaičius vienodas. Nugalėtojo nustatyti negalima.',
        'final_result': 'Rungtynių rezultatas',
        'champion': 'Čempionas',
        'close_result': 'Uždaryti rezultatą'},
 'lv': {'control': 'Tiesneša vadība',
        'audience': 'Skatītāju ekrāns',
        'left_plus': 'Pa kreisi +1',
        'left_minus': 'Pa kreisi -1',
        'swap': 'Mainīt puses',
        'reset': 'Atiestatīt rezultātu',
        'edit_names': 'Rediģēt komandas',
        'fullscreen': 'Pilnekrāns',
        'right_minus': 'Pa labi -1',
        'right_plus': 'Pa labi +1',
        'start': 'Sākt taimeri',
        'pause': 'Pauzēt taimeri',
        'reset_clock': 'Atiestatīt taimeri',
        'record': 'Reģistrēt setu',
        'settings': 'Spēles iestatījumi',
        'instructions': 'Norādījumi',
        'language': 'Valoda',
        'about': 'Par programmu',
        'left_name': 'Kreisās komandas nosaukums',
        'right_name': 'Labās komandas nosaukums',
        'match_title': 'Spēles nosaukums',
        'current_game': 'Pašreizējais sets',
        'wins': 'Uzvarētie seti',
        'game': 'Sets {game}',
        'ok': 'Labi',
        'cancel': 'Atcelt',
        'yes': 'Jā',
        'no': 'Nē',
        'tied': 'Rezultāts ir neizšķirts. Uzvarētāju nevar reģistrēt.',
        'confirm': 'Reģistrēt {winner} kā seta {game} uzvarētāju?\nRezultāts: {score}\nPievieno uzvaru, atiestata rezultātu un sāk nākamo setu.',
        'invalid': 'Ievadiet nosaukumu, pozitīvu seta numuru un nenegatīvu uzvaru skaitu.',
        'display_settings': 'Ekrāna iestatījumi',
        'display_error': 'Pārbaudiet Windows ekrāna iestatījumus.',
        'direction': 'Kreisā un labā puse attiecas uz tiesneša ekrānu.',
        'single': 'Viena ekrāna režīms',
        'help': 'Pievienojiet klēpjdatoru ārējam monitoram vai TV un Windows izvēlieties Extend.\nTiesneša un skatītāju rezultāti redzami pretējā secībā un sinhroni.',
        'shortcuts': 'Tastatūras īsceļi',
        'developer': 'Izstrādāja Whisker',
        'email': 'E-pasts',
        'free': 'Šī programma ir bezmaksas.',
        'rights': 'Visas tiesības aizsargātas.',
        'default_left': 'Rīga',
        'default_right': 'Jelgava',
        'default_title': 'Starpskolu sacensības',
        'exit_fullscreen': 'Iziet no pilnekrāna',
        'confirm_language': 'Mainīt valodu uz {language}?',
        'team_color': 'Komandas paneļa krāsa',
        'browse_image': 'Izvēlēties attēlu…',
        'remove_image': 'Noņemt attēlu',
        'image_hint': 'Izvēlieties vismaz 1920 × 1600 pikseļu attēlu ar attiecību 6:5.',
        'image_error': 'Attēlu nevar atvērt.',
        'announce_final': 'Paziņot galīgo uzvarētāju',
        'final_confirm': 'Beigt spēli un paziņot uzvarētāju?',
        'final_pending': 'Vispirms reģistrēs pašreizējo setu.',
        'final_tied': 'Uzvarēto setu skaits ir vienāds. Uzvarētāju nevar noteikt.',
        'final_result': 'Spēles rezultāts',
        'champion': 'Čempions',
        'close_result': 'Aizvērt rezultātu'},
 'et': {'control': 'Kohtuniku juhtimine',
        'audience': 'Publiku ekraan',
        'left_plus': 'Vasak +1',
        'left_minus': 'Vasak -1',
        'swap': 'Vaheta pooled',
        'reset': 'Nulli punktid',
        'edit_names': 'Muuda võistkondi',
        'fullscreen': 'Täisekraan',
        'right_minus': 'Parem -1',
        'right_plus': 'Parem +1',
        'start': 'Käivita taimer',
        'pause': 'Peata taimer',
        'reset_clock': 'Nulli taimer',
        'record': 'Salvesta geim',
        'settings': 'Matši seaded',
        'instructions': 'Juhised',
        'language': 'Keel',
        'about': 'Teave',
        'left_name': 'Vasaku võistkonna nimi',
        'right_name': 'Parema võistkonna nimi',
        'match_title': 'Matši nimi',
        'current_game': 'Praegune geim',
        'wins': 'Võidetud geimid',
        'game': 'Geim {game}',
        'ok': 'OK',
        'cancel': 'Loobu',
        'yes': 'Jah',
        'no': 'Ei',
        'tied': 'Punktid on võrdsed. Võitjat ei saa salvestada.',
        'confirm': 'Salvestada {winner} geimi {game} võitjana?\nPunktid: {score}\nLisatakse üks võit, punktid nullitakse ja algab järgmine geim.',
        'invalid': 'Sisesta nimi, positiivne geimi number ja mittenegatiivne võitude arv.',
        'display_settings': 'Ekraaniseaded',
        'display_error': 'Kontrolli Windowsi ekraaniseadeid.',
        'direction': 'Vasak ja parem on kohtuniku ekraani järgi.',
        'single': 'Ühe ekraani režiim',
        'help': 'Ühenda sülearvuti välise monitori või TV-ga ja vali Windowsis Extend.\nKohtuniku ja publiku punktid kuvatakse vastupidises järjekorras sünkroonselt.',
        'shortcuts': 'Klaviatuuri otseteed',
        'developer': 'Arendas Whisker',
        'email': 'E-post',
        'free': 'See tarkvara on tasuta.',
        'rights': 'Kõik õigused kaitstud.',
        'default_left': 'Tallinn',
        'default_right': 'Tartu',
        'default_title': 'Koolidevaheline võistlus',
        'exit_fullscreen': 'Välju täisekraanilt',
        'confirm_language': 'Vahetada keeleks {language}?',
        'team_color': 'Võistkonna paneeli värv',
        'browse_image': 'Vali pilt…',
        'remove_image': 'Eemalda pilt',
        'image_hint': 'Vali vähemalt 1920 × 1600 pikslit suur pilt kuvasuhtega 6:5.',
        'image_error': 'Pilti ei saa avada.',
        'announce_final': 'Kuuluta lõplik võitja',
        'final_confirm': 'Lõpetada matš ja kuulutada võitja?',
        'final_pending': 'Kõigepealt salvestatakse praegune geim.',
        'final_tied': 'Võidetud geimide arv on võrdne. Võitjat ei saa määrata.',
        'final_result': 'Matši tulemus',
        'champion': 'Meister',
        'close_result': 'Sulge tulemus'},
 'om': {'control': "To'annoo abbaa murtii",
        'audience': 'Iskiriinii daawwattootaa',
        'left_plus': 'Bitaa +1',
        'left_minus': 'Bitaa -1',
        'swap': 'Gama jijjiiri',
        'reset': 'Qabxii haqi',
        'edit_names': 'Garee gulaali',
        'fullscreen': 'Iskiriinii guutuu',
        'right_minus': 'Mirga -1',
        'right_plus': 'Mirga +1',
        'start': 'Yeroo jalqabi',
        'pause': 'Yeroo dhaabi',
        'reset_clock': 'Yeroo deebisi',
        'record': 'Tapha galmeessi',
        'settings': "Qindaa'ina taphaa",
        'instructions': 'Qajeelfama',
        'language': 'Afaan',
        'about': "Waa'ee",
        'left_name': 'Maqaa garee bitaa',
        'right_name': 'Maqaa garee mirgaa',
        'match_title': 'Maqaa taphaa',
        'current_game': 'Tapha ammaa',
        'wins': 'Taphoota injifatan',
        'game': 'Tapha {game}',
        'ok': 'Tole',
        'cancel': 'Dhiisi',
        'yes': 'Eeyyee',
        'no': 'Lakki',
        'tied': "Qabxiin wal qixa. Injifataan galmaa'uu hin danda'u.",
        'confirm': "{winner} injifataa tapha {game} ta'ee haa galmaa'u?\nQabxii: {score}\nInjifannoo tokko dabali, qabxii zeeroo godhi, tapha itti aanu jalqabi.",
        'invalid': 'Maqaa, lakkoofsa taphaa pozatiivii fi lakkoofsa injifannoo negaatiivii hin taane galchi.',
        'display_settings': "Qindaa'ina iskiriinii",
        'display_error': "Qindaa'ina iskiriinii Windows ilaali.",
        'direction': 'Bitaa fi mirgi akka iskiriinii abbaa murtiitti.',
        'single': 'Haala iskiriinii tokko',
        'help': "Laptopii iskiriinii alaa yookaan TV wajjin walqabsiisi, Windows keessatti Extend fili.\nQabxiin abbaa murtii fi daawwattootaa tartiiba faallaan yeroo tokkotti mul'ata.",
        'shortcuts': 'Karaalee gabaabaa kiiboordii',
        'developer': 'Whisker hojjete',
        'email': 'Imeelii',
        'free': 'Sooftiweeriin kun bilisa.',
        'rights': 'Mirgi hundi eegama.',
        'default_left': 'Adaamaa',
        'default_right': 'Jimmaa',
        'default_title': 'Dorgommii manneen barnootaa',
        'exit_fullscreen': "Iskiriinii guutuu keessaa ba'i",
        'confirm_language': 'Afaan gara {language} jijjiiruu?',
        'team_color': 'Halluu paanaalii garee',
        'browse_image': 'Suuraa fili…',
        'remove_image': 'Suuraa haqi',
        'image_hint': 'Suuraa yoo xiqqaate 1920 × 1600 piikselii fi reeshiyoo 6:5 qabu fili.',
        'image_error': "Suuraan banamuu hin danda'u.",
        'announce_final': 'Injifataa dhumaa beeksisi',
        'final_confirm': 'Tapha xumuriitii injifataa dhumaa beeksisuu?',
        'final_pending': 'Tapha ammaa duraan galmeessina.',
        'final_tied': "Lakkoofsi injifannoo wal qixa. Injifataan dhumaa murtaa'uu hin danda'u.",
        'final_result': "Bu'aa taphaa",
        'champion': 'Shaampiyoona',
        'close_result': "Bu'aa cufi"},
 'ff': {'control': 'Ɗowgol alkali',
        'audience': 'Jiytirgal yiyɓe',
        'left_plus': 'Nano +1',
        'left_minus': 'Nano -1',
        'swap': 'Waylu ɗe',
        'reset': 'Artir limgal',
        'edit_names': 'Taƴto fedde',
        'fullscreen': 'Jiytirgal timmungal',
        'right_minus': 'Ñaamo -1',
        'right_plus': 'Ñaamo +1',
        'start': 'Fuɗɗo waktu',
        'pause': 'Dartin waktu',
        'reset_clock': 'Artir waktu',
        'record': 'Winndu fijirde',
        'settings': 'Teelte fijirde',
        'instructions': 'Tinndinooje',
        'language': 'Ɗemngal',
        'about': 'Baɗte',
        'left_name': 'Innde fedde nano',
        'right_name': 'Innde fedde ñaamo',
        'match_title': 'Innde fijirde',
        'current_game': 'Fijirde jooni',
        'wins': 'Fijirɗe foolaaɗe',
        'game': 'Fijirde {game}',
        'ok': 'Awa',
        'cancel': 'Haaytu',
        'yes': 'Eey',
        'no': 'Alaa',
        'tied': 'Limgal fotii. Fooloowo waawaa winndeede.',
        'confirm': 'Winnda {winner} ko fooloowo fijirde {game}?\nLimgal: {score}\nƁeydu foolaare gooto, artir limgal e sifir, fuɗɗo fijirde aroore.',
        'invalid': 'Naatnu innde, limgal fijirde ɓurɗo sifir e limoore foolaaji ɓurɗe walla foti e sifir.',
        'display_settings': 'Teelte jiytirgal',
        'display_error': 'Ƴeewto teelte jiytirgal Windows.',
        'direction': 'Nano e ñaamo ko e jiytirgal alkali.',
        'single': 'Jiytirgal gootol',
        'help': 'Jokkondir laptop e jiytirgal goɗngal walla TV, suɓo Extend e Windows.\nLimgal alkali e yiyɓe hollirtee e ɗaɗol lelngol e sahaa gooto.',
        'shortcuts': 'Laabi raɓɓiɗi clavier',
        'developer': 'Whisker waɗi ɗum',
        'email': 'Iimeel',
        'free': 'Jaaynde ndee ko meere.',
        'rights': 'Hakkeeji fof hisnaama.',
        'default_left': 'Garoua',
        'default_right': 'Maroua',
        'default_title': 'Fijirde hakkunde janngirɗe',
        'exit_fullscreen': 'Yaltu e jiytirgal timmungal',
        'confirm_language': 'Waylu ɗemngal to {language}?',
        'team_color': 'Noone panel fedde',
        'browse_image': 'Suɓo natal…',
        'remove_image': 'Ittu natal',
        'image_hint': 'Suɓo natal 1920 × 1600 piksel walla ɓuri, e reesiyo 6:5.',
        'image_error': 'Natal waawaa udditeede.',
        'announce_final': 'Bangin fooloowo sakkitiika',
        'final_confirm': 'Timmu fijirde, bangin fooloowo sakkitiika?',
        'final_pending': 'Fijirde jooni winndetee tawo.',
        'final_tied': 'Limoore foolaaji fotii. Fooloowo sakkitiika waawaa suɓeede.',
        'final_result': 'Keɓal fijirde',
        'champion': 'Fooloowo',
        'close_result': 'Uddu keɓal'},
 'ln': {'control': 'Bokambi ya arbitre',
        'audience': 'Ekrá ya batali',
        'left_plus': 'Lobɔ́kɔ́ ya mwǎsi +1',
        'left_minus': 'Lobɔ́kɔ́ ya mwǎsi -1',
        'swap': 'Bongolá mipanzi',
        'reset': 'Zongisá bapwɛ na zéro',
        'edit_names': 'Bongisá makipi',
        'fullscreen': 'Ekrá mobimba',
        'right_minus': 'Lobɔ́kɔ́ ya mobali -1',
        'right_plus': 'Lobɔ́kɔ́ ya mobali +1',
        'start': 'Bandá ntango',
        'pause': 'Telemisá ntango',
        'reset_clock': 'Zongisá ntango na zéro',
        'record': 'Komá seti',
        'settings': 'Paramɛ́trɛ ya lisano',
        'instructions': 'Malako',
        'language': 'Lokótá',
        'about': 'Na ntina ya',
        'left_name': 'Nkombo ya ekipi ya mwǎsi',
        'right_name': 'Nkombo ya ekipi ya mobali',
        'match_title': 'Nkombo ya lisano',
        'current_game': 'Seti ya sikoyo',
        'wins': 'Seti oyo balongi',
        'game': 'Seti {game}',
        'ok': 'Malamu',
        'cancel': 'Longolá',
        'yes': 'Ɛɛ',
        'no': 'Tɛ',
        'tied': 'Bapwɛ ekokani. Tokoki kokoma molongi te.',
        'confirm': 'Tokoma {winner} molongi ya seti {game}?\nBapwɛ: {score}\nBakisa seti moko, zongisa bapwɛ na zéro mpe banda seti elandi.',
        'invalid': 'Tyá nkombo, nimero ya seti koleka zéro mpe motángo ya elonga oyo ezali na nse ya zéro te.',
        'display_settings': 'Paramɛ́trɛ ya ekrá',
        'display_error': 'Talá paramɛ́trɛ ya ekrá ya Windows.',
        'direction': 'Mwǎsi mpe mobali ezali kolanda ekrá ya arbitre.',
        'single': 'Mode ya ekrá moko',
        'help': 'Kangisá laptop na ekrá ya libándá to TV mpe poná Extend na Windows.\nBapwɛ ya arbitre mpe batali emonanaka na molɔngɔ́ ekeseni na ntango moko.',
        'shortcuts': 'Bafungola ya mokuse',
        'developer': 'Whisker nde asali yango',
        'email': 'Email',
        'free': 'Logiciel oyo ezali ofele.',
        'rights': 'Makoki nyonso ebatelami.',
        'default_left': 'Kinshasa',
        'default_right': 'Mbandaka',
        'default_title': 'Momekano kati na biteyelo',
        'exit_fullscreen': 'Bimá na ekrá mobimba',
        'confirm_language': 'Bongola lokótá na {language}?',
        'team_color': 'Langi ya paneli ya ekipi',
        'browse_image': 'Poná elilingi…',
        'remove_image': 'Longolá elilingi',
        'image_hint': 'Poná elilingi ya 1920 × 1600 pixels to koleka, na ratio 6:5.',
        'image_error': 'Elilingi ekoki kofungwama te.',
        'announce_final': 'Sakolá molongi ya nsuka',
        'final_confirm': 'Silisa lisano mpe sakola molongi ya nsuka?',
        'final_pending': 'Seti ya sikoyo ekokomama liboso.',
        'final_tied': 'Motángo ya seti ya elonga ekokani. Molongi ya nsuka akoki koyebana te.',
        'final_result': 'Mbano ya lisano',
        'champion': 'Molongi',
        'close_result': 'Kangá mbano'},
 'mg': {'control': "Fanaraha-mason'ny mpitsara",
        'audience': "Efijery ho an'ny mpijery",
        'left_plus': 'Havia +1',
        'left_minus': 'Havia -1',
        'swap': 'Ampifamadiho',
        'reset': 'Avereno aotra ny isa',
        'edit_names': 'Ovay ny ekipa',
        'fullscreen': 'Efijery feno',
        'right_minus': 'Havanana -1',
        'right_plus': 'Havanana +1',
        'start': 'Atombohy ny famantaranandro',
        'pause': 'Ajanony vetivety ny fotoana',
        'reset_clock': 'Avereno aotra ny fotoana',
        'record': 'Raketo ny lalao',
        'settings': 'Fikirana lalao',
        'instructions': 'Torolalana',
        'language': 'Fiteny',
        'about': 'Mombamomba',
        'left_name': "Anaran'ny ekipa havia",
        'right_name': "Anaran'ny ekipa havanana",
        'match_title': "Lohatenin'ny lalao",
        'current_game': 'Lalao ankehitriny',
        'wins': 'Lalao nandresena',
        'game': 'Lalao {game}',
        'ok': 'Ekena',
        'cancel': 'Ajanony',
        'yes': 'Eny',
        'no': 'Tsia',
        'tied': 'Mitovy ny isa. Tsy azo raketina ny mpandresy.',
        'confirm': "Raketo ho mpandresy amin'ny lalao {game} i {winner}?\nIsa: {score}\nAmpiana fandresena iray, averina aotra ny isa ary manomboka ny lalao manaraka.",
        'invalid': "Ampidiro ny lohateny, laharan'ny lalao mihoatra ny aotra ary isan'ny fandresena tsy miiba.",
        'display_settings': 'Fikirana efijery',
        'display_error': 'Hamarino ny fikirana efijery Windows.',
        'direction': "Havia sy havanana araka ny efijerin'ny mpitsara.",
        'single': 'Efijery tokana',
        'help': "Ampifandraiso amin'ny efijery ivelany na TV ny solosaina ary fidio Extend ao Windows.\nMifanohitra ny filaharan'ny isa amin'ny efijerin'ny mpitsara sy ny mpijery ary miara-miseho.",
        'shortcuts': 'Hitsin-dàlana fitendry',
        'developer': "Novolavolain'i Whisker",
        'email': 'Mailaka',
        'free': 'Maimaim-poana ity rindrambaiko ity.',
        'rights': 'Voatokana ny zo rehetra.',
        'default_left': 'Antananarivo',
        'default_right': 'Toamasina',
        'default_title': 'Fifaninanana an-tsekoly',
        'exit_fullscreen': "Hiala amin'ny efijery feno",
        'confirm_language': 'Hanova fiteny ho {language}?',
        'team_color': "Lokon'ny takelaka ekipa",
        'browse_image': 'Misafidiana sary…',
        'remove_image': 'Esory ny sary',
        'image_hint': "Misafidiana sary farafahakeliny 1920 × 1600 piksel sy tahan'ny 6:5.",
        'image_error': 'Tsy azo sokafana ny sary.',
        'announce_final': 'Ambarao ny mpandresy farany',
        'final_confirm': 'Hamarana ny lalao ka hanambara ny mpandresy farany?',
        'final_pending': 'Horaketina aloha ny lalao ankehitriny.',
        'final_tied': "Mitovy ny isan'ny fandresena. Tsy azo faritana ny mpandresy farany.",
        'final_result': 'Vokatry ny lalao',
        'champion': 'Tompondaka',
        'close_result': 'Hidio ny vokatra'},
 'rw': {'control': "Igenzura ry'umusifuzi",
        'audience': "Ecran y'abareba",
        'left_plus': 'Ibumoso +1',
        'left_minus': 'Ibumoso -1',
        'swap': 'Hindura impande',
        'reset': 'Subiza amanota kuri zeru',
        'edit_names': 'Hindura amakipe',
        'fullscreen': 'Ecran yuzuye',
        'right_minus': 'Iburyo -1',
        'right_plus': 'Iburyo +1',
        'start': 'Tangira igihe',
        'pause': 'Hagarika igihe gato',
        'reset_clock': 'Subiza igihe kuri zeru',
        'record': 'Andika umukino',
        'settings': "Igenamiterere ry'umukino",
        'instructions': 'Amabwiriza',
        'language': 'Ururimi',
        'about': 'Ibyerekeye',
        'left_name': "Izina ry'ikipe y'ibumoso",
        'right_name': "Izina ry'ikipe y'iburyo",
        'match_title': "Izina ry'umukino",
        'current_game': 'Umukino uriho',
        'wins': 'Imikino batsinze',
        'game': 'Umukino {game}',
        'ok': 'Yego',
        'cancel': 'Reka',
        'yes': 'Yego',
        'no': 'Oya',
        'tied': 'Amanota angana. Nta watsinze wandikwa.',
        'confirm': "Andika {winner} nk'uwatsinze umukino {game}?\nAmanota: {score}\nHiyongeraho intsinzi imwe, amanota asubira kuri zeru, umukino ukurikira ugatangira.",
        'invalid': "Andika izina, nimero y'umukino iruta zeru n'umubare w'intsinzi utari munsi ya zeru.",
        'display_settings': 'Igenamiterere rya ecran',
        'display_error': 'Reba igenamiterere rya ecran muri Windows.',
        'direction': "Ibumoso n'iburyo bikurikiza ecran y'umusifuzi.",
        'single': 'Ecran imwe',
        'help': "Huza laptop na ecran yo hanze cyangwa TV uhitemo Extend muri Windows.\nAmanota y'umusifuzi n'abareba agaragara mu buryo bunyuranye icyarimwe.",
        'shortcuts': 'Amagambo ahinnye ya clavier',
        'developer': 'Yakozwe na Whisker',
        'email': 'Imeyili',
        'free': 'Iyi porogaramu ni ubuntu.',
        'rights': 'Uburenganzira bwose burabitswe.',
        'default_left': 'Kigali',
        'default_right': 'Huye',
        'default_title': "Amarushanwa hagati y'amashuri",
        'exit_fullscreen': 'Sohoka muri ecran yuzuye',
        'confirm_language': 'Hindura ururimi rube {language}?',
        'team_color': "Ibara rya panel y'ikipe",
        'browse_image': 'Hitamo ifoto…',
        'remove_image': 'Kuraho ifoto',
        'image_hint': 'Hitamo ifoto nibura 1920 × 1600 pikseli ifite igipimo cya 6:5.',
        'image_error': 'Ifoto ntishobora gufunguka.',
        'announce_final': 'Tangaza uwatsinze wa nyuma',
        'final_confirm': 'Soza umukino utangaze uwatsinze wa nyuma?',
        'final_pending': 'Umukino uriho uzandikwa mbere.',
        'final_tied': "Imibare y'imikino batsinze irangana. Uwatsinze wa nyuma ntamenyekana.",
        'final_result': 'Ibyavuye mu mukino',
        'champion': 'Nyampinga',
        'close_result': 'Funga ibisubizo'},
 'sn': {'control': 'Kudzora kwemuridzi wepembe',
        'audience': 'Sikirini yevaoni',
        'left_plus': 'Kuruboshwe +1',
        'left_minus': 'Kuruboshwe -1',
        'swap': 'Chinjanisa mativi',
        'reset': 'Dzosa zvibodzwa pazero',
        'edit_names': 'Gadzirisa zvikwata',
        'fullscreen': 'Sikirini yakazara',
        'right_minus': 'Kurudyi -1',
        'right_plus': 'Kurudyi +1',
        'start': 'Tanga nguva',
        'pause': 'Misa nguva kwechinguvana',
        'reset_clock': 'Dzosa nguva pazero',
        'record': 'Nyora mutambo',
        'settings': 'Zvirongwa zvemutambo',
        'instructions': 'Mirayiridzo',
        'language': 'Mutauro',
        'about': 'Pamusoro',
        'left_name': 'Zita rechikwata chekuruboshwe',
        'right_name': 'Zita rechikwata chekurudyi',
        'match_title': 'Zita remutambo',
        'current_game': 'Mutambo wazvino',
        'wins': 'Mitambo yakahwinwa',
        'game': 'Mutambo {game}',
        'ok': 'Zvakanaka',
        'cancel': 'Kanzura',
        'yes': 'Hongu',
        'no': 'Kwete',
        'tied': 'Zvibodzwa zvakaenzana. Mukundi haanyorwi.',
        'confirm': 'Nyora {winner} semukundi wemutambo {game}?\nZvibodzwa: {score}\nWedzera kuhwina kumwe, dzosa zvibodzwa pazero, tanga mutambo unotevera.',
        'invalid': 'Isa zita, nhamba yemutambo inopfuura zero uye nhamba yekuhwina isiri pasi pezero.',
        'display_settings': 'Zvirongwa zvesikirini',
        'display_error': 'Tarisa zvirongwa zvesikirini zveWindows.',
        'direction': 'Kuruboshwe nekurudyi zvinoenderana nesikirini yemuridzi wepembe.',
        'single': 'Sikirini imwe',
        'help': 'Batanidza laptop nesikirini yekunze kana TV, sarudza Extend muWindows.\nZvibodzwa zvemuridzi wepembe nevaoni zvinoratidzwa zvakachinjana panguva imwe chete.',
        'shortcuts': 'Mapfupikiso ekibhodhi',
        'developer': 'Yakagadzirwa naWhisker',
        'email': 'Imeyili',
        'free': 'Software iyi ndeyemahara.',
        'rights': 'Kodzero dzose dzakachengetedzwa.',
        'default_left': 'Harare',
        'default_right': 'Mutare',
        'default_title': 'Makwikwi ezvikoro',
        'exit_fullscreen': 'Buda musikirini yakazara',
        'confirm_language': 'Chinja mutauro kuva {language}?',
        'team_color': 'Ruvara rwepaneru yechikwata',
        'browse_image': 'Sarudza mufananidzo…',
        'remove_image': 'Bvisa mufananidzo',
        'image_hint': 'Sarudza mufananidzo une 1920 × 1600 mapikseli kana kupfuura uye reshiyo 6:5.',
        'image_error': 'Mufananidzo haugoni kuvhurwa.',
        'announce_final': 'Zivisa mukundi wekupedzisira',
        'final_confirm': 'Pedzisa mutambo uzivise mukundi wekupedzisira?',
        'final_pending': 'Mutambo wazvino uchanyorwa kutanga.',
        'final_tied': 'Kuhwina kwakaenzana. Mukundi wekupedzisira haazivikanwi.',
        'final_result': 'Mhedzisiro yemutambo',
        'champion': 'Shasha',
        'close_result': 'Vhara mhedzisiro'},
 'yua': {'control': "Nu'ukbesaj árbitro",
         'audience': "Pantalla ti' ilnáalo'ob",
         'left_plus': "Ts'íik +1",
         'left_minus': "Ts'íik -1",
         'swap': "Jeel k'áaxo'ob",
         'reset': "Su'ut puntos ti' cero",
         'edit_names': "K'ex múuch'o'ob",
         'fullscreen': 'Pantalla tuláakal',
         'right_minus': "No'oj -1",
         'right_plus': "No'oj +1",
         'start': "Chúunul k'iin",
         'pause': "Wa'atal k'iin",
         'reset_clock': "Su'ut k'iin",
         'record': "Ts'íib ba'axal",
         'settings': "Nu'ukbesaj ba'axal",
         'instructions': "A'almajt'aano'ob",
         'language': "T'aan",
         'about': "Yóok'ol",
         'left_name': "K'aaba' múuch' ts'íik",
         'right_name': "K'aaba' múuch' no'oj",
         'match_title': "K'aaba' ba'axal",
         'current_game': "Ba'axal bejla'e'",
         'wins': "Ba'axalo'ob na'ala'an",
         'game': "Ba'axal {game}",
         'ok': "Ma'alob",
         'cancel': "P'atik",
         'yes': "Je'el",
         'no': "Ma'",
         'tied': "Keet puntos. Ma' béeyak u ts'íibta'al máax na'alnaj.",
         'confirm': "Ts'íib {winner} bey máax na'alnaj ba'axal {game}?\nPuntos: {score}\nTs'áa jun na'ajal, su'ut puntos ti' cero, chúunul uláak' ba'axal.",
         'invalid': "Ts'íib k'aaba', número ba'axal jach ma'anal ti' cero yéetel xook na'ajal ma' yáanal cero.",
         'display_settings': "Nu'ukbesaj pantalla",
         'display_error': "Il nu'ukbesaj pantalla ich Windows.",
         'direction': "Ts'íik yéetel no'oj ti' pantalla árbitro.",
         'single': 'Jun pantalla',
         'help': "K'áax laptop yéetel uláak' pantalla wa TV, yeey Extend ich Windows.\nPuntos árbitro yéetel ilnáalo'ob ku chíikpajal jejeláas tu k'áato'ob ich juntéen.",
         'shortcuts': 'Bejil teclado',
         'developer': "Meenta'an tumen Whisker",
         'email': 'Correo electrónico',
         'free': "Le software je'ela' ma' tojol.",
         'rights': "Tuláakal páajtalilo'ob kanáanta'an.",
         'default_left': 'Valladolid',
         'default_right': 'Tizimín',
         'default_title': "Ba'axal ichil najil xooko'ob",
         'exit_fullscreen': "Jóok'ol ti' pantalla tuláakal",
         'confirm_language': "K'ex t'aan ti' {language}?",
         'team_color': "Booxil panel múuch'",
         'browse_image': 'Yeey oochel…',
         'remove_image': "Luk's oochel",
         'image_hint': "Yeey oochel 1920 × 1600 píxeles wa ma'anal, yéetel proporción 6:5.",
         'image_error': "Ma' béeyak u je'ebel oochel.",
         'announce_final': "A'al máax na'alnaj tu ts'ook",
         'final_confirm': "Ts'o'oks ba'axal yéetel a'al máax na'alnaj?",
         'final_pending': "Yáax ku ts'íibta'al ba'axal bejla'e'.",
         'final_tied': "Keet xook na'ajal. Ma' béeyak u yojéelta'al máax na'alnaj tu ts'ook.",
         'final_result': "Ba'ax ku jóok'ol ti' ba'axal",
         'champion': "Na'alnáal",
         'close_result': 'Mak resultado'},
 'ht': {'control': 'Kontwòl abit',
        'audience': 'Ekran espektatè',
        'left_plus': 'Gòch +1',
        'left_minus': 'Gòch -1',
        'swap': 'Chanje bò',
        'reset': 'Mete nòt a zewo',
        'edit_names': 'Modifye ekip yo',
        'fullscreen': 'Tout ekran',
        'right_minus': 'Dwat -1',
        'right_plus': 'Dwat +1',
        'start': 'Kòmanse kwonomèt',
        'pause': 'Poz kwonomèt',
        'reset_clock': 'Mete kwonomèt a zewo',
        'record': 'Anrejistre pati',
        'settings': 'Paramèt match',
        'instructions': 'Enstriksyon',
        'language': 'Lang',
        'about': 'Konsènan',
        'left_name': 'Non ekip agoch',
        'right_name': 'Non ekip adwat',
        'match_title': 'Non match',
        'current_game': 'Pati aktyèl',
        'wins': 'Pati genyen',
        'game': 'Pati {game}',
        'ok': 'Dakò',
        'cancel': 'Anile',
        'yes': 'Wi',
        'no': 'Non',
        'tied': 'Nòt yo egal. Nou pa ka anrejistre yon gayan.',
        'confirm': 'Anrejistre {winner} kòm gayan pati {game}?\nNòt: {score}\nAjoute yon viktwa, mete nòt a zewo epi kòmanse pwochen pati a.',
        'invalid': 'Antre yon non, yon nimewo pati pozitif ak kantite viktwa ki pa negatif.',
        'display_settings': 'Paramèt ekran',
        'display_error': 'Verifye paramèt ekran Windows.',
        'direction': 'Gòch ak dwat dapre ekran abit la.',
        'single': 'Mòd yon sèl ekran',
        'help': 'Konekte laptop la ak yon monitè ekstèn oswa televizyon, chwazi Extend nan Windows.\nNòt abit ak espektatè yo parèt nan lòd envèse an menm tan.',
        'shortcuts': 'Rakousi klavye',
        'developer': 'Devlope pa Whisker',
        'email': 'Imèl',
        'free': 'Lojisyèl sa a gratis.',
        'rights': 'Tout dwa rezève.',
        'default_left': 'Pòtoprens',
        'default_right': 'Okap',
        'default_title': 'Konpetisyon ant lekòl',
        'exit_fullscreen': 'Sòti tout ekran',
        'confirm_language': 'Chanje lang pou {language}?',
        'team_color': 'Koulè panèl ekip',
        'browse_image': 'Chwazi imaj…',
        'remove_image': 'Retire imaj',
        'image_hint': 'Chwazi yon imaj omwen 1920 × 1600 piksèl ak rapò 6:5.',
        'image_error': 'Nou pa ka ouvri imaj la.',
        'announce_final': 'Anonse gayan final',
        'final_confirm': 'Fini match la epi anonse gayan final la?',
        'final_pending': 'Pati aktyèl la ap anrejistre an premye.',
        'final_tied': 'Kantite pati genyen yo egal. Pa gen gayan final.',
        'final_result': 'Rezilta match',
        'champion': 'Chanpyon',
        'close_result': 'Fèmen rezilta'},
 'tpi': {'control': 'Bos bilong referi',
         'audience': 'Skren bilong ol manmeri',
         'left_plus': 'Lep +1',
         'left_minus': 'Lep -1',
         'swap': 'Senisim sait',
         'reset': 'Putim poin long 0',
         'edit_names': 'Senisim tim',
         'fullscreen': 'Ful skren',
         'right_minus': 'Rait -1',
         'right_plus': 'Rait +1',
         'start': 'Statim taim',
         'pause': 'Malolo taim',
         'reset_clock': 'Putim taim long 0',
         'record': 'Rekodim gem',
         'settings': 'Seting bilong resis',
         'instructions': 'Tok stia',
         'language': 'Tokples',
         'about': 'Toksave long progrem',
         'left_name': 'Nem bilong tim lep',
         'right_name': 'Nem bilong tim rait',
         'match_title': 'Nem bilong resis',
         'current_game': 'Gem nau',
         'wins': 'Ol gem ol i winim',
         'game': 'Gem {game}',
         'ok': 'Orait',
         'cancel': 'Kanselim',
         'yes': 'Yes',
         'no': 'Nogat',
         'tied': 'Poin i wankain. I no gat winman bilong rekodim.',
         'confirm': 'Rekodim {winner} olsem winman bilong gem {game}?\nPoin: {score}\nPutim wanpela win, putim poin long 0 na statim neks gem.',
         'invalid': 'Putim nem, namba bilong gem i winim 0 na namba bilong win i no daunbilo long 0.',
         'display_settings': 'Seting bilong skren',
         'display_error': 'Sekim seting bilong skren long Windows.',
         'direction': 'Lep na rait i bihainim skren bilong referi.',
         'single': 'Wanpela skren',
         'help': 'Joinim laptop long narapela skren o TV na makim Extend long Windows.\nPoin bilong referi na ol manmeri i stap long narapela sait na senis wantaim.',
         'shortcuts': 'Rot sot bilong kibod',
         'developer': 'Whisker i wokim',
         'email': 'Imel',
         'free': 'Dispela sofwea i fri.',
         'rights': 'Olgeta rait i stap.',
         'default_left': 'Lae',
         'default_right': 'Madang',
         'default_title': 'Resis namel long ol skul',
         'exit_fullscreen': 'Lusim ful skren',
         'confirm_language': 'Senisim tokples i go long {language}?',
         'team_color': 'Kala bilong panel tim',
         'browse_image': 'Makim piksa…',
         'remove_image': 'Rausim piksa',
         'image_hint': 'Makim piksa i gat 1920 × 1600 piksel o moa na ratio 6:5.',
         'image_error': 'I no inap opim piksa.',
         'announce_final': 'Tokaut long laspela winman',
         'final_confirm': 'Pinisim resis na tokaut long laspela winman?',
         'final_pending': 'Rekodim gem nau pastaim.',
         'final_tied': 'Namba bilong ol win i wankain. I no gat laspela winman.',
         'final_result': 'Risel bilong resis',
         'champion': 'Sempion',
         'close_result': 'Pasim risel'},
 'pis': {'control': 'Kontrol blo refri',
         'audience': 'Skren blo pipol',
         'left_plus': 'Lef +1',
         'left_minus': 'Lef -1',
         'swap': 'Senisim saed',
         'reset': 'Putim skoa lo 0',
         'edit_names': 'Senisim tim',
         'fullscreen': 'Ful skren',
         'right_minus': 'Raet -1',
         'right_plus': 'Raet +1',
         'start': 'Startim taem',
         'pause': 'Stopem taem lelebet',
         'reset_clock': 'Putim taem lo 0',
         'record': 'Rekodem gem',
         'settings': 'Seting blo match',
         'instructions': 'Instruction',
         'language': 'Langguis',
         'about': 'Abaot',
         'left_name': 'Nem blo lef tim',
         'right_name': 'Nem blo raet tim',
         'match_title': 'Nem blo match',
         'current_game': 'Gem distaem',
         'wins': 'Olketa gem winim',
         'game': 'Gem {game}',
         'ok': 'Orait',
         'cancel': 'Kansolem',
         'yes': 'Ia',
         'no': 'Nomoa',
         'tied': 'Skoa semsem. No savve rekodem winner.',
         'confirm': 'Rekodem {winner} olsem winner blo gem {game}?\nSkoa: {score}\nAddim wan win, putim skoa lo 0 and startim nara gem.',
         'invalid': 'Putim nem, namba blo gem winim 0 and namba blo win no andanit lo 0.',
         'display_settings': 'Seting blo skren',
         'display_error': 'Chekim seting blo skren lo Windows.',
         'direction': 'Lef and raet hem followim skren blo refri.',
         'single': 'Wan skren nomoa',
         'help': 'Joinim laptop witim narafala skren or TV, chusim Extend lo Windows.\nSkoa blo refri and pipol hem show lo difren saed and senis tugeta.',
         'shortcuts': 'Sotkat blo kibod',
         'developer': 'Whisker nao wakem',
         'email': 'Email',
         'free': 'Disfala software hem free.',
         'rights': 'Olketa raet reservem.',
         'default_left': 'Honiara',
         'default_right': 'Auki',
         'default_title': 'Kompetison blo olketa skul',
         'exit_fullscreen': 'Go aot lo ful skren',
         'confirm_language': 'Senisim langguis go lo {language}?',
         'team_color': 'Kala blo tim panel',
         'browse_image': 'Chusim piksa…',
         'remove_image': 'Tekemaot piksa',
         'image_hint': 'Chusim piksa 1920 × 1600 pixel or moa witim ratio 6:5.',
         'image_error': 'No savve openem piksa.',
         'announce_final': 'Talemaot final winner',
         'final_confirm': 'Finisim match and talemaot final winner?',
         'final_pending': 'Rekodem current gem firstaem.',
         'final_tied': 'Namba blo win hem semsem. No savve faendem final winner.',
         'final_result': 'Result blo match',
         'champion': 'Champion',
         'close_result': 'Klosem result'},
 'bi': {'control': 'Kontrol blong refri',
        'audience': 'Skren blong man we oli wajem',
        'left_plus': 'Left +1',
        'left_minus': 'Left -1',
        'swap': 'Jenisim saed',
        'reset': 'Putum poen long 0',
        'edit_names': 'Jenisim tim',
        'fullscreen': 'Ful skren',
        'right_minus': 'Raet -1',
        'right_plus': 'Raet +1',
        'start': 'Statem taem',
        'pause': 'Stopem taem smol',
        'reset_clock': 'Putum taem long 0',
        'record': 'Rekodem gem',
        'settings': 'Seting blong maj',
        'instructions': 'Instraksen',
        'language': 'Lanwis',
        'about': 'Long saed blong',
        'left_name': 'Nem blong lef tim',
        'right_name': 'Nem blong raet tim',
        'match_title': 'Nem blong maj',
        'current_game': 'Gem naoia',
        'wins': 'Ol gem we oli winim',
        'game': 'Gem {game}',
        'ok': 'OK',
        'cancel': 'Kanselem',
        'yes': 'Yes',
        'no': 'No',
        'tied': 'Poen i sem mak. I no save rekodem wina.',
        'confirm': 'Rekodem {winner} olsem wina blong gem {game}?\nPoen: {score}\nAdemap wan win, putum poen long 0 mo statem nekis gem.',
        'invalid': 'Putum nem, namba blong gem i bitim 0 mo namba blong win i no daon long 0.',
        'display_settings': 'Seting blong skren',
        'display_error': 'Jekem seting blong skren long Windows.',
        'direction': 'Lef mo raet i folem skren blong refri.',
        'single': 'Wan skren nomo',
        'help': 'Joenem laptop long narafala skren o TV, jusum Extend long Windows.\nPoen blong refri mo ol man we oli wajem i stap long defren saed mo i jenis wantaem.',
        'shortcuts': 'Sotkat blong kibod',
        'developer': 'Whisker i mekem',
        'email': 'Imel',
        'free': 'Sofwea ia i fri.',
        'rights': 'Ol raet oli stap.',
        'default_left': 'Port Vila',
        'default_right': 'Luganville',
        'default_title': 'Kompetisen blong ol skul',
        'exit_fullscreen': 'Aot long ful skren',
        'confirm_language': 'Jenisim lanwis i go long {language}?',
        'team_color': 'Kala blong panel blong tim',
        'browse_image': 'Jusum pija…',
        'remove_image': 'Tekemaot pija',
        'image_hint': 'Jusum pija we i gat 1920 × 1600 piksel o moa wetem ratio 6:5.',
        'image_error': 'I no save openem pija.',
        'announce_final': 'Talemaot las wina',
        'final_confirm': 'Finisim maj mo talemaot las wina?',
        'final_pending': 'Gem naoia bambae i rekod fastaem.',
        'final_tied': 'Namba blong win i sem mak. I no save faenem las wina.',
        'final_result': 'Risal blong maj',
        'champion': 'Jampion',
        'close_result': 'Klosem risal'},
 'fj': {'control': 'Lewai ni dauveilewai',
        'audience': 'Sikirini ni sarasara',
        'left_plus': 'iMawi +1',
        'left_minus': 'iMawi -1',
        'swap': 'Veisautaka na yasa',
        'reset': 'Vakalesuya na maka ki na 0',
        'edit_names': 'Veisautaka na timi',
        'fullscreen': 'Sikirini taucoko',
        'right_minus': 'iMatau -1',
        'right_plus': 'iMatau +1',
        'start': 'Tekivuna na gauna',
        'pause': 'Tarova vakalekaleka na gauna',
        'reset_clock': 'Vakalesuya na gauna',
        'record': 'Volaitukutukutaka na qito',
        'settings': 'Tuvatuva ni qito',
        'instructions': 'iDusidusi',
        'language': 'Vosa',
        'about': 'Me baleta',
        'left_name': 'Yaca ni timi imawi',
        'right_name': 'Yaca ni timi imatau',
        'match_title': 'Yaca ni veiqati',
        'current_game': 'Qito ena gauna oqo',
        'wins': 'Qito sa qaqa',
        'game': 'Qito {game}',
        'ok': 'Io',
        'cancel': 'Bokoca',
        'yes': 'Io',
        'no': 'Sega',
        'tied': 'Sa tautauvata na maka. Sega ni rawa ni volai na qaqa.',
        'confirm': 'Volai {winner} me qaqa ni qito {game}?\nMaka: {score}\nKuria e dua na qaqa, vakalesuya na maka ki na 0 ka tekivuna na qito tarava.',
        'invalid': 'Vola na yaca, naba ni qito e sivia na 0 kei na iwiliwili ni qaqa e sega ni lailai mai na 0.',
        'display_settings': 'Tuvatuva ni sikirini',
        'display_error': 'Raica na tuvatuva ni sikirini ena Windows.',
        'direction': 'iMawi kei imatau e baleta na sikirini ni dauveilewai.',
        'single': 'Dua ga na sikirini',
        'help': 'Semata na laptop ki na sikirini e tautuba se TV ka digitaka Extend ena Windows.\nE veibasai na maka ni dauveilewai kei na sarasara ka laurai vata.',
        'shortcuts': 'Sala lekaleka ni kibodi',
        'developer': 'Cakava o Whisker',
        'email': 'Imeli',
        'free': 'E sega ni saumi na parokaramu oqo.',
        'rights': 'Maroroi na dodonu kece.',
        'default_left': 'Suva',
        'default_right': 'Lautoka',
        'default_title': 'Veisisivi ni koronivuli',
        'exit_fullscreen': 'Biuta na sikirini taucoko',
        'confirm_language': 'Veisautaka na vosa ki na {language}?',
        'team_color': 'Roka ni panel ni timi',
        'browse_image': 'Digitaka na iyaloyalo…',
        'remove_image': 'Kauta laivi na iyaloyalo',
        'image_hint': 'Digitaka na iyaloyalo 1920 × 1600 pixels se sivia kei na ratio 6:5.',
        'image_error': 'Sega ni rawa ni dolavi na iyaloyalo.',
        'announce_final': 'Tukuna na qaqa ni otioti',
        'final_confirm': 'Tinia na veiqati ka tukuna na qaqa ni otioti?',
        'final_pending': 'Ena volai e liu na qito oqo.',
        'final_tied': 'Sa tautauvata na iwiliwili ni qaqa. Sega ni rawa ni kilai na qaqa ni otioti.',
        'final_result': 'Macala ni veiqati',
        'champion': 'Qaqa',
        'close_result': 'Sogota na macala'},
 'gil': {'control': 'Te tautaeka n tia motikitaeka',
         'audience': 'Te sikirini n tia mataku',
         'left_plus': 'Mairi +1',
         'left_minus': 'Mairi -1',
         'swap': 'Bita iterana',
         'reset': 'Kaoki te point nakon 0',
         'edit_names': 'Bita te tiim',
         'fullscreen': 'Te sikirini ni kabane',
         'right_minus': 'Atai -1',
         'right_plus': 'Atai +1',
         'start': 'Moana te tai',
         'pause': 'Katoka te tai',
         'reset_clock': 'Kaoki te tai nakon 0',
         'record': 'Rekotina te takakaro',
         'settings': 'Raoiroi ni takakaro',
         'instructions': 'Reirei',
         'language': 'Taetae',
         'about': 'Rongorongo',
         'left_name': 'Aran te tiim mairi',
         'right_name': 'Aran te tiim atai',
         'match_title': 'Aran te takakaro',
         'current_game': 'Te takakaro ngkai',
         'wins': 'Takakaro aika toka',
         'game': 'Takakaro {game}',
         'ok': 'E riai',
         'cancel': 'Buaka',
         'yes': 'Eng',
         'no': 'Tiaki',
         'tied': 'E boraoi point. E aki kona n rekoata te tia toka.',
         'confirm': 'Rekotina {winner} bwa tia toka ni takakaro {game}?\nPoint: {score}\nRiai n ikotaki te toka teuana, kaoki point nakon 0 ao moana te takakaro are imwiina.',
         'invalid': 'Koreia te ara, numero ni takakaro ae riaon 0 ao mwaiti ni toka ae aki nanoan 0.',
         'display_settings': 'Raoiroi ni sikirini',
         'display_error': 'Taraia raoiroi ni sikirini n Windows.',
         'direction': 'Mairi ao atai mai iroun te tia motikitaeka.',
         'single': 'Te sikirini teuana',
         'help': 'Ikota laptop ma te sikirini tinaniku ke TV ao rinea Extend n Windows.\nPoint ni tia motikitaeka ao tia mataku e kaoti n iterana aika a kaokoro n te tai ae ti tebo.',
         'shortcuts': 'Kotan ni keyboard',
         'developer': 'Karikirakeaki iroun Whisker',
         'email': 'Imweira',
         'free': 'Akea boon te software aei.',
         'rights': 'A kawakinaki inaomata ni kabane.',
         'default_left': 'Bairiki',
         'default_right': 'Betio',
         'default_title': 'Kakaitau i marenan reirei',
         'exit_fullscreen': 'Oki man te sikirini ni kabane',
         'confirm_language': 'Bita taetae nakon {language}?',
         'team_color': 'Kara ni panel ni tiim',
         'browse_image': 'Rinea te tamnei…',
         'remove_image': 'Katea te tamnei',
         'image_hint': 'Rinea tamnei ae 1920 × 1600 piksel ke riaona ao ratio 6:5.',
         'image_error': 'E aki kona n kaukaki te tamnei.',
         'announce_final': 'Kaota te tia toka ae imwiina',
         'final_confirm': 'Katoka te takakaro ao kaota te tia toka ae imwiina?',
         'final_pending': 'Moan rekoata te takakaro ngkai.',
         'final_tied': 'A boraoi mwaiti ni toka. E aki kona n ataaki te tia toka ae imwiina.',
         'final_result': 'An toke n takakaro',
         'champion': 'Tia toka',
         'close_result': 'Kataua te tabo n toke'},
 'mi': {'control': 'Mana whakahaere a te kaiwawao',
        'audience': 'Mata mā ngā kaimātakitaki',
        'left_plus': 'Mauī +1',
        'left_minus': 'Mauī -1',
        'swap': 'Huri taha',
        'reset': 'Tautuhi anō ngā piro',
        'edit_names': 'Whakatika tīma',
        'fullscreen': 'Mata katoa',
        'right_minus': 'Matau -1',
        'right_plus': 'Matau +1',
        'start': 'Tīmatahia te taima',
        'pause': 'Whakatārewatia te taima',
        'reset_clock': 'Tautuhi anō te taima',
        'record': 'Tuhia te kēmu',
        'settings': 'Tautuhinga whakataetae',
        'instructions': 'Tohutohu',
        'language': 'Reo',
        'about': 'Mō te pūmanawa',
        'left_name': 'Ingoa tīma mauī',
        'right_name': 'Ingoa tīma matau',
        'match_title': 'Ingoa whakataetae',
        'current_game': 'Kēmu o nāianei',
        'wins': 'Ngā kēmu kua toa',
        'game': 'Kēmu {game}',
        'ok': 'Ka pai',
        'cancel': 'Whakakore',
        'yes': 'Āe',
        'no': 'Kāo',
        'tied': 'He ōrite ngā piro. Kāore e taea te tuhi toa.',
        'confirm': 'Tuhia a {winner} hei toa o te kēmu {game}?\nPiro: {score}\nKa tāpirihia he toa kotahi, ka whakahokia ngā piro ki te kore, ka tīmata te kēmu whai muri.',
        'invalid': 'Tāurua he ingoa, he tau kēmu nui ake i te kore me te maha o ngā toa kāore i raro i te kore.',
        'display_settings': 'Tautuhinga mata',
        'display_error': 'Tirohia ngā tautuhinga mata o Windows.',
        'direction': 'Ko mauī me matau e ai ki te mata o te kaiwawao.',
        'single': 'Aratau mata kotahi',
        'help': 'Honoa te pona ki tētahi mata o waho, pouaka whakaata rānei, ka kōwhiri Extend i Windows.\nKa puta ngā piro o te kaiwawao me te kaimātakitaki i ngā taha tauaro, i te wā kotahi.',
        'shortcuts': 'Ngā pokatata papapātuhi',
        'developer': 'Nā Whisker i hanga',
        'email': 'Īmēra',
        'free': 'He kore utu tēnei pūmanawa.',
        'rights': 'Pūmau ngā mana katoa.',
        'default_left': 'Rotorua',
        'default_right': 'Tūranga-nui-a-Kiwa',
        'default_title': 'Whakataetae ā-kura',
        'exit_fullscreen': 'Puta i te mata katoa',
        'confirm_language': 'Hurihia te reo ki {language}?',
        'team_color': 'Tae o te paewhiri tīma',
        'browse_image': 'Kōwhiri whakaahua…',
        'remove_image': 'Tango whakaahua',
        'image_hint': 'Kōwhiria he whakaahua 1920 × 1600 pika neke atu, me te ōwehenga 6:5.',
        'image_error': 'Kāore e taea te whakatuwhera i te whakaahua.',
        'announce_final': 'Pānuihia te toa whakamutunga',
        'final_confirm': 'Whakamutua te whakataetae, pānuihia te toa whakamutunga?',
        'final_pending': 'Ka tuhia tuatahitia te kēmu o nāianei.',
        'final_tied': 'He ōrite ngā kēmu kua toa. Kāore e kitea te toa whakamutunga.',
        'final_result': 'Hua o te whakataetae',
        'champion': 'Toa',
        'close_result': 'Katia ngā hua'},
 'to': {'control': 'Pule ʻa e laufali',
        'audience': 'Sikīni kau mamata',
        'left_plus': 'Toʻohema +1',
        'left_minus': 'Toʻohema -1',
        'swap': 'Fetongi tafaʻaki',
        'reset': 'Fakafoki poini ki he 0',
        'edit_names': 'Liliu timi',
        'fullscreen': 'Sikīni kakato',
        'right_minus': 'Toʻomataʻu -1',
        'right_plus': 'Toʻomataʻu +1',
        'start': 'Kamata taimi',
        'pause': 'Taʻofi fakataimi',
        'reset_clock': 'Fakafoki taimi ki he 0',
        'record': 'Lekooti vaʻinga',
        'settings': 'Ngaahi fokotuʻutuʻu ʻo e feʻauhi',
        'instructions': 'Fakahinohino',
        'language': 'Lea',
        'about': 'Fekauʻaki',
        'left_name': 'Hingoa timi toʻohema',
        'right_name': 'Hingoa timi toʻomataʻu',
        'match_title': 'Hingoa feʻauhi',
        'current_game': 'Vaʻinga lolotonga',
        'wins': 'Vaʻinga kuo ikuna',
        'game': 'Vaʻinga {game}',
        'ok': 'Sai',
        'cancel': 'Kaniseli',
        'yes': 'ʻIo',
        'no': 'ʻIkai',
        'tied': 'ʻOku tatau e poini. ʻIkai lava lekooti ʻa e ikuna.',
        'confirm': 'Lekooti ʻa {winner} ko e ikuna ʻo e vaʻinga {game}?\nPoini: {score}\nTānaki ha ikuna ʻe taha, fakafoki poini ki he 0 pea kamata vaʻinga hoko.',
        'invalid': 'Fakahū hingoa, fika ʻo e vaʻinga lahi hake ʻi he 0 mo e lahi ʻo e ikuna ʻoku ʻikai siʻi hifo ʻi he '
                   '0.',
        'display_settings': 'Fokotuʻutuʻu sikīni',
        'display_error': 'Vakai ki he fokotuʻutuʻu sikīni Windows.',
        'direction': 'Toʻohema mo toʻomataʻu ʻo fakatatau ki he sikīni ʻa e laufali.',
        'single': 'Sikīni ʻe taha',
        'help': 'Fakahoko laptop ki ha sikīni kehe pe TV pea fili Extend ʻi Windows.\nʻOku fehangahangai poini ʻa e laufali mo e kau mamata pea fakafoʻou fakataha.',
        'shortcuts': 'Ngaahi halanga nounou ʻo e kīpoti',
        'developer': 'Faʻu ʻe Whisker',
        'email': 'ʻĪmeili',
        'free': 'ʻOku taʻetotongi ʻa e polokalama ni.',
        'rights': 'Maʻu ʻa e totonu kotoa.',
        'default_left': 'Nukuʻalofa',
        'default_right': 'Neiafu',
        'default_title': 'Feʻauhi fakavahe ako',
        'exit_fullscreen': 'Hū ki tuʻa mei he sikīni kakato',
        'confirm_language': 'Liliu lea ki he {language}?',
        'team_color': 'Lanu paneli timi',
        'browse_image': 'Fili ha fakatātā…',
        'remove_image': 'Toʻo ʻa e fakatātā',
        'image_hint': 'Fili ha fakatātā 1920 × 1600 pixels pe lahi ange mo e ratio 6:5.',
        'image_error': 'ʻIkai lava fakaava ʻa e fakatātā.',
        'announce_final': 'Fanongonongo ʻa e ikuna fakaʻosi',
        'final_confirm': 'Fakaʻosi feʻauhi pea fanongonongo ʻa e ikuna fakaʻosi?',
        'final_pending': 'ʻE lekooti ʻuluaki ʻa e vaʻinga lolotonga.',
        'final_tied': 'ʻOku tatau e lahi ʻo e ikuna. ʻIkai lava fili ʻa e ikuna fakaʻosi.',
        'final_result': 'Ola ʻo e feʻauhi',
        'champion': 'Toʻa',
        'close_result': 'Tāpuni ola'},
 'sm': {'control': 'Pule a le laufali',
        'audience': 'Lau a tagata matamata',
        'left_plus': 'Agavale +1',
        'left_minus': 'Agavale -1',
        'swap': 'Fesuiaʻi itu',
        'reset': 'Toe seti ‘ai i le 0',
        'edit_names': 'Suia ʻau',
        'fullscreen': 'Lau atoa',
        'right_minus': 'Taumatau -1',
        'right_plus': 'Taumatau +1',
        'start': 'Amata le taimi',
        'pause': 'Taofi mo sina taimi',
        'reset_clock': 'Toe seti le taimi',
        'record': 'Faamau le ta‘aloga',
        'settings': 'Faiga o le tauvaga',
        'instructions': 'Faatonuga',
        'language': 'Gagana',
        'about': 'E uiga i',
        'left_name': 'Igoa o le ʻau agavale',
        'right_name': 'Igoa o le ʻau taumatau',
        'match_title': 'Igoa o le tauvaga',
        'current_game': 'Ta‘aloga nei',
        'wins': 'Ta‘aloga na manumalo ai',
        'game': 'Ta‘aloga {game}',
        'ok': 'Ua lelei',
        'cancel': 'Fa‘aleaogāina',
        'yes': 'Ioe',
        'no': 'Leai',
        'tied': 'E tutusa ‘ai. E lē mafai ona faamau se manumalo.',
        'confirm': 'Faamau {winner} o le manumalo o le ta‘aloga {game}?\n‘Ai: {score}\nFaaopoopo le manumalo e tasi, toe seti ‘ai i le 0 ma amata le isi ta‘aloga.',
        'invalid': 'Ulufale le igoa, numera o le ta‘aloga e sili i le 0 ma le numera o manumalo e lē itiiti i le 0.',
        'display_settings': 'Faiga o le lau',
        'display_error': 'Siaki faiga o le lau i Windows.',
        'direction': 'Agavale ma taumatau e tusa ma le lau a le laufali.',
        'single': 'Tasi le lau',
        'help': 'Faafesoʻotaʻi le laptop i se lau i fafo po o le TV, filifili Extend i Windows.\nE fesuiaʻi itu o ‘ai a le laufali ma tagata matamata ma faaali faatasi.',
        'shortcuts': 'Ala pupuu o le piano',
        'developer': 'Na faia e Whisker',
        'email': 'Imeli',
        'free': 'E leai se totogi o lenei polokalame.',
        'rights': 'Ua taofia aia tatau uma.',
        'default_left': 'Apia',
        'default_right': 'Vaitele',
        'default_title': 'Tauvaga i le va o aʻoga',
        'exit_fullscreen': 'Alu ese mai le lau atoa',
        'confirm_language': 'Suia le gagana i le {language}?',
        'team_color': 'Lanu o le paneli o le ʻau',
        'browse_image': 'Filifili ata…',
        'remove_image': 'Aveese ata',
        'image_hint': 'Filifili se ata e 1920 × 1600 pikseli pe sili atu, ma le fua 6:5.',
        'image_error': 'E lē mafai ona tatala le ata.',
        'announce_final': 'Faailoa le manumalo mulimuli',
        'final_confirm': 'Faaiʻu le tauvaga ma faailoa le manumalo mulimuli?',
        'final_pending': 'E faamau muamua le ta‘aloga nei.',
        'final_tied': 'E tutusa le aofaʻi o manumalo. E lē mafai ona iloa le manumalo mulimuli.',
        'final_result': 'Iʻuga o le tauvaga',
        'champion': 'Siamupini',
        'close_result': 'Tapuni le iʻuga'},
 'ty': {'control': 'Faatereraa a te auvaha haava',
        'audience': 'Hohoʻa no te feia mataitai',
        'left_plus': 'Aui +1',
        'left_minus': 'Aui -1',
        'swap': 'Taui i te pae',
        'reset': 'Faahoʻi i te numera i te 0',
        'edit_names': 'Taui i te pǔpǔ',
        'fullscreen': 'Hohoʻa taatoa',
        'right_minus': 'Atau -1',
        'right_plus': 'Atau +1',
        'start': 'Haamata i te hora',
        'pause': 'Faafaaea i te hora',
        'reset_clock': 'Faahoʻi i te hora i te 0',
        'record': 'Papaʻi i te hautiraa',
        'settings': 'Faanahoraa hautiraa',
        'instructions': 'Aratairaa',
        'language': 'Reo',
        'about': 'No nia i',
        'left_name': 'Iʻoa pǔpǔ aui',
        'right_name': 'Iʻoa pǔpǔ atau',
        'match_title': 'Iʻoa tataʻuraa',
        'current_game': 'Hautiraa i teie nei',
        'wins': 'Hautiraa re',
        'game': 'Hautiraa {game}',
        'ok': 'Maitaʻi',
        'cancel': 'Faaore',
        'yes': 'E',
        'no': 'Aita',
        'tied': 'Ua aifaito te numera. Eita te upootia e papaʻihia.',
        'confirm': 'Papaʻi ia {winner} ei upootia o te hautiraa {game}?\nNumera: {score}\nA amui hoê re, faahoʻi i te numera i te 0 e haamata i te hautiraa i muri.',
        'invalid': 'A papaʻi i te iʻoa, te numera hautiraa hau atu i te 0 e te rahiraa re e ere i raro i te 0.',
        'display_settings': 'Faanahoraa hohoʻa',
        'display_error': 'A hiʻo i te faanahoraa hohoʻa Windows.',
        'direction': 'Aui e atau ia au i te hohoʻa a te auvaha haava.',
        'single': 'Hoê hohoʻa',
        'help': 'A tuʻati i te laptop i te tahi hohoʻa aore ra TV, a maiti Extend i Windows.\nE faaitehia te numera a te auvaha haava e a te feia mataitai i te pae taa ê i te hoê â taime.',
        'shortcuts': 'Eʻa poto o te taviri',
        'developer': 'Hamanihia e Whisker',
        'email': 'Rata uira',
        'free': 'E mea tamoni ore teie porotarama.',
        'rights': 'Ua tapeʻahia te mau tiʻaraa atoa.',
        'default_left': 'Papeʻete',
        'default_right': 'Faaa',
        'default_title': 'Tataʻuraa i rotopu i te mau fare haapiiraa',
        'exit_fullscreen': 'Faarue i te hohoʻa taatoa',
        'confirm_language': 'Taui i te reo ei {language}?',
        'team_color': 'U o te papa pǔpǔ',
        'browse_image': 'Maiti i te hohoʻa…',
        'remove_image': 'Iriti i te hohoʻa',
        'image_hint': 'A maiti i te hohoʻa 1920 × 1600 piketera aore ra hau atu, e te faito 6:5.',
        'image_error': 'Eita te hohoʻa e matara.',
        'announce_final': 'Faaite i te upootia hopea',
        'final_confirm': 'Faaoti i te tataʻuraa e faaite i te upootia hopea?',
        'final_pending': 'E papaʻihia na mua te hautiraa i teie nei.',
        'final_tied': 'Ua aifaito te rahiraa re. Eita te upootia hopea e itehia.',
        'final_result': 'Hopearaa tataʻuraa',
        'champion': 'Toa',
        'close_result': 'Opani i te hopearaa'},
 'haw': {'control': 'Mana o ka luna pāʻani',
         'audience': 'Pale no ka poʻe mākaʻikaʻi',
         'left_plus': 'Hema +1',
         'left_minus': 'Hema -1',
         'swap': 'Kuapo ʻaoʻao',
         'reset': 'Hoʻonoho helu i ka 0',
         'edit_names': 'Hoʻololi kime',
         'fullscreen': 'Pale piha',
         'right_minus': 'ʻĀkau -1',
         'right_plus': 'ʻĀkau +1',
         'start': 'Hoʻomaka uaki',
         'pause': 'Hoʻomaha uaki',
         'reset_clock': 'Hoʻihoʻi uaki i ka 0',
         'record': 'Kākau i ka pāʻani',
         'settings': 'Nā hoʻonohonoho pāʻani',
         'instructions': 'Nā kuhikuhi',
         'language': 'ʻŌlelo',
         'about': 'E pili ana',
         'left_name': 'Inoa kime hema',
         'right_name': 'Inoa kime ʻākau',
         'match_title': 'Inoa hoʻokūkū',
         'current_game': 'Pāʻani o kēia manawa',
         'wins': 'Nā pāʻani i lanakila ai',
         'game': 'Pāʻani {game}',
         'ok': 'Maikaʻi',
         'cancel': 'Hoʻopau',
         'yes': 'ʻAe',
         'no': 'ʻAʻole',
         'tied': 'Ua like nā helu. ʻAʻole hiki ke kākau i ka mea lanakila.',
         'confirm': 'E kākau iā {winner} ma ke ʻano he lanakila o ka pāʻani {game}?\nHelu: {score}\nHoʻohui i hoʻokahi lanakila, hoʻihoʻi helu i ka 0 a hoʻomaka i ka pāʻani aʻe.',
         'invalid': 'E hoʻokomo i ka inoa, ka helu pāʻani ma luna o 0 a me ka helu lanakila ʻaʻole ma lalo o 0.',
         'display_settings': 'Nā hoʻonohonoho pale',
         'display_error': 'E nānā i nā hoʻonohonoho pale o Windows.',
         'direction': 'Pili ka hema me ka ʻākau i ka pale luna pāʻani.',
         'single': 'Hoʻokahi pale',
         'help': 'Hoʻohui i ke kamepiula lawe i kekahi pale waho a i ʻole TV a koho iā Extend ma Windows.\nHōʻike ʻia nā helu ma nā ʻaoʻao kūʻē i ka manawa like.',
         'shortcuts': 'Nā pōkole papa kī',
         'developer': 'Na Whisker i hana',
         'email': 'Leka uila',
         'free': 'Manuahi kēia polokalamu.',
         'rights': 'Mālama ʻia nā kuleana a pau.',
         'default_left': 'Honolulu',
         'default_right': 'Hilo',
         'default_title': 'Hoʻokūkū ma waena o nā kula',
         'exit_fullscreen': 'Haʻalele i ka pale piha',
         'confirm_language': 'E hoʻololi i ka ʻōlelo i {language}?',
         'team_color': 'Waihoʻoluʻu panel kime',
         'browse_image': 'Koho kiʻi…',
         'remove_image': 'Wehe i ke kiʻi',
         'image_hint': 'E koho i kiʻi 1920 × 1600 pikela a ʻoi me ka lākiō 6:5.',
         'image_error': 'ʻAʻole hiki ke wehe i ke kiʻi.',
         'announce_final': 'Hoʻolaha i ka lanakila hope',
         'final_confirm': 'Hoʻopau i ka hoʻokūkū a hoʻolaha i ka lanakila hope?',
         'final_pending': 'E kākau mua ʻia ka pāʻani o kēia manawa.',
         'final_tied': 'Ua like ka helu lanakila. ʻAʻole hiki ke koho i ka lanakila hope.',
         'final_result': 'Hopena hoʻokūkū',
         'champion': 'Poʻokela',
         'close_result': 'Pani i ka hopena'},
 'eo': {'control': 'Regilo de arbitraciisto',
        'audience': 'Ekrano por spektantoj',
        'left_plus': 'Maldekstre +1',
        'left_minus': 'Maldekstre -1',
        'swap': 'Interŝanĝi flankojn',
        'reset': 'Nuligi poentojn',
        'edit_names': 'Redakti teamojn',
        'fullscreen': 'Plenekrane',
        'right_minus': 'Dekstre -1',
        'right_plus': 'Dekstre +1',
        'start': 'Startigi tempomezurilon',
        'pause': 'Paŭzigi tempomezurilon',
        'reset_clock': 'Restarigi tempomezurilon',
        'record': 'Registri ludon',
        'settings': 'Agordoj de matĉo',
        'instructions': 'Instrukcioj',
        'language': 'Lingvo',
        'about': 'Pri',
        'left_name': 'Nomo de maldekstra teamo',
        'right_name': 'Nomo de dekstra teamo',
        'match_title': 'Nomo de matĉo',
        'current_game': 'Aktuala ludo',
        'wins': 'Gajnitaj ludoj',
        'game': 'Ludo {game}',
        'ok': 'Bone',
        'cancel': 'Nuligi',
        'yes': 'Jes',
        'no': 'Ne',
        'tied': 'La poentoj egalas. Ne eblas registri gajninton.',
        'confirm': 'Ĉu registri {winner} kiel gajninton de ludo {game}?\nPoentoj: {score}\nAldoniĝas unu venko, la poentoj nuliĝas kaj la sekva ludo komenciĝas.',
        'invalid': 'Enigu nomon, pozitivan ludnumeron kaj nenegativan nombron de venkoj.',
        'display_settings': 'Ekranaj agordoj',
        'display_error': 'Kontrolu la ekranajn agordojn de Windows.',
        'direction': 'Maldekstro kaj dekstro rilatas al la ekrano de la arbitraciisto.',
        'single': 'Unuekrana reĝimo',
        'help': 'Konektu tekkomputilon al ekstera ekrano aŭ televidilo kaj elektu Extend en Windows.\nLa poentoj de arbitraciisto kaj spektantoj aperas en inversa ordo samtempe.',
        'shortcuts': 'Klavkombinoj',
        'developer': 'Disvolvita de Whisker',
        'email': 'Retpoŝto',
        'free': 'Ĉi tiu programaro estas senpaga.',
        'rights': 'Ĉiuj rajtoj rezervitaj.',
        'default_left': 'Bjalistoko',
        'default_right': 'Roterdamo',
        'default_title': 'Interlerneja konkurso',
        'exit_fullscreen': 'Eliri plenekranan reĝimon',
        'confirm_language': 'Ĉu ŝanĝi la lingvon al {language}?',
        'team_color': 'Koloro de la teampanelo',
        'browse_image': 'Elekti bildon…',
        'remove_image': 'Forigi bildon',
        'image_hint': 'Elektu bildon de almenaŭ 1920 × 1600 bilderoj kun bildformato 6:5.',
        'image_error': 'Ne eblas malfermi la bildon.',
        'announce_final': 'Anonci la finan gajninton',
        'final_confirm': 'Ĉu fini la matĉon kaj anonci la finan gajninton?',
        'final_pending': 'La aktuala ludo estos registrita unue.',
        'final_tied': 'La nombro de gajnitaj ludoj egalas. Ne eblas determini finan gajninton.',
        'final_result': 'Rezulto de la matĉo',
        'champion': 'Ĉampiono',
        'close_result': 'Fermi la rezulton'}})
TRANSLATIONS.update({'ga': {'control': 'Rialú an réiteora',
        'audience': 'Taispeáint don lucht féachana',
        'left_plus': 'Clé +1',
        'left_minus': 'Clé -1',
        'swap': 'Malartaigh',
        'reset': 'Athshocraigh an scór',
        'edit_names': 'Cuir foirne in eagar',
        'fullscreen': 'Lánscáileán',
        'right_minus': 'Deas -1',
        'right_plus': 'Deas +1',
        'start': 'Tosaigh an t-amadóir',
        'pause': 'Cuir an t-amadóir ar sos',
        'reset_clock': 'Athshocraigh an t-amadóir',
        'record': 'Taifead an cluiche',
        'settings': 'Socruithe an chomórtais',
        'instructions': 'Treoracha',
        'language': 'Teanga',
        'about': 'Maidir leis',
        'left_name': 'Ainm na foirne ar chlé',
        'right_name': 'Ainm na foirne ar dheis',
        'match_title': 'Teideal an chomórtais',
        'current_game': 'Cluiche reatha',
        'wins': 'Cluichí buaite',
        'game': 'Cluiche {game}',
        'ok': 'OK',
        'cancel': 'Cealaigh',
        'yes': 'Tá',
        'no': 'Níl',
        'tied': 'Tá na scóir cothrom. Ní féidir buaiteoir a thaifeadadh.',
        'confirm': 'Taifead {winner} mar bhuaiteoir chluiche {game}?\n'
                   'Scór: {score}\n'
                   'Cuirtear cluiche buaite amháin leis, athshocraítear an scór agus tosaíonn an chéad '
                   'chluiche eile.',
        'invalid': 'Cuir isteach teideal, uimhir dhearfach don chluiche agus líon cluichí buaite nach bhfuil '
                   'diúltach.',
        'display_settings': 'Socruithe taispeána',
        'display_error': 'Seiceáil socruithe taispeána Windows.',
        'direction': 'Baineann clé agus deas le scáileán rialaithe an réiteora.',
        'single': 'Mód aon scáileáin',
        'help': 'Ceangail ríomhaire glúine le monatóir seachtrach nó teilifís agus roghnaigh Extend i '
                'socruithe taispeána Windows.\n'
                'Feictear na scóir in ord droim ar ais ar an dá scáileán, sioncronaithe i bhfíor-am.',
        'shortcuts': 'Aicearraí méarchláir',
        'developer': 'Forbartha ag Whisker',
        'email': 'Ríomhphost',
        'free': 'Cuirtear na bogearraí seo ar fáil saor in aisce.',
        'rights': 'Gach ceart ar cosaint.',
        'default_left': 'Baile Átha Cliath',
        'default_right': 'Corcaigh',
        'default_title': 'Comórtas Idirscoile',
        'exit_fullscreen': 'Scoir den lánscáileán',
        'confirm_language': 'Athraigh an teanga go {language}?',
        'team_color': 'Dath phainéal na foirne',
        'browse_image': 'Brabhsáil íomhánna…',
        'remove_image': 'Bain an íomhá',
        'image_hint': 'Uaslódáil íomhá le 1920 × 1600 picteilín ar a laghad agus cóimheas treoíochta 6:5.',
        'image_error': 'Ní féidir an íomhá seo a oscailt.',
        'announce_final': 'Fógair an buaiteoir deiridh',
        'final_confirm': 'Cuir deireadh leis an gcomórtas agus fógair an buaiteoir deiridh?',
        'final_pending': 'Taifeadfar an cluiche reatha ar dtús.',
        'final_tied': 'Tá líon na gcluichí buaite cothrom. Ní féidir buaiteoir deiridh a chinneadh.',
        'final_result': 'Toradh an chomórtais',
        'champion': 'Curadh',
        'close_result': 'Dún an toradh'},
 'cy': {'control': 'Rheolaeth y dyfarnwr',
        'audience': 'Sgrin y gynulleidfa',
        'left_plus': 'Chwith +1',
        'left_minus': 'Chwith -1',
        'swap': 'Cyfnewid',
        'reset': 'Ailosod y sgôr',
        'edit_names': 'Golygu timau',
        'fullscreen': 'Sgrin lawn',
        'right_minus': 'De -1',
        'right_plus': 'De +1',
        'start': 'Cychwyn yr amserydd',
        'pause': "Oedi'r amserydd",
        'reset_clock': 'Ailosod yr amserydd',
        'record': "Cofnodi'r gêm",
        'settings': "Gosodiadau'r gystadleuaeth",
        'instructions': 'Cyfarwyddiadau',
        'language': 'Iaith',
        'about': 'Ynghylch',
        'left_name': "Enw'r tîm chwith",
        'right_name': "Enw'r tîm de",
        'match_title': 'Teitl y gystadleuaeth',
        'current_game': 'Gêm gyfredol',
        'wins': 'Gemau a enillwyd',
        'game': 'Gêm {game}',
        'ok': 'Iawn',
        'cancel': 'Canslo',
        'yes': 'Ie',
        'no': 'Na',
        'tied': "Mae'r sgoriau'n gyfartal. Ni ellir cofnodi enillydd.",
        'confirm': 'Cofnodi {winner} yn enillydd gêm {game}?\n'
                   'Sgôr: {score}\n'
                   'Ychwanegir un gêm at yr enillydd, ailosodir y sgôr a dechreuir y gêm nesaf.',
        'invalid': "Rhowch deitl, rhif gêm positif a nifer o gemau a enillwyd nad yw'n negatif.",
        'display_settings': 'Gosodiadau arddangos',
        'display_error': 'Gwiriwch osodiadau arddangos Windows.',
        'direction': "Mae chwith a de yn cyfeirio at sgrin reoli'r dyfarnwr.",
        'single': 'Modd un sgrin',
        'help': 'Cysylltwch liniadur â monitor allanol neu deledu a dewiswch Extend yng ngosodiadau '
                'arddangos Windows.\n'
                "Mae'r sgoriau ar sgriniau'r dyfarnwr a'r gynulleidfa mewn trefn wrthdro ac yn cydamseru "
                'mewn amser real.',
        'shortcuts': 'Llwybrau byr bysellfwrdd',
        'developer': 'Datblygwyd gan Whisker',
        'email': 'E-bost',
        'free': 'Darperir y feddalwedd hon am ddim.',
        'rights': 'Cedwir pob hawl.',
        'default_left': 'Caerdydd',
        'default_right': 'Abertawe',
        'default_title': 'Cystadleuaeth Ryngysgol',
        'exit_fullscreen': 'Gadael y sgrin lawn',
        'confirm_language': 'Newid yr iaith i {language}?',
        'team_color': 'Lliw panel y tîm',
        'browse_image': 'Pori am ddelwedd…',
        'remove_image': "Tynnu'r ddelwedd",
        'image_hint': 'Llwythwch ddelwedd o leiaf 1920 × 1600 picsel gyda chymhareb agwedd 6:5.',
        'image_error': 'Ni ellir agor y ddelwedd hon.',
        'announce_final': "Cyhoeddi'r enillydd terfynol",
        'final_confirm': "Gorffen y gystadleuaeth a chyhoeddi'r enillydd terfynol?",
        'final_pending': 'Cofnodir y gêm gyfredol yn gyntaf.',
        'final_tied': 'Mae nifer y gemau a enillwyd yn gyfartal. Ni ellir pennu enillydd terfynol.',
        'final_result': 'Canlyniad y gystadleuaeth',
        'champion': 'Pencampwr',
        'close_result': "Cau'r canlyniad"},
 'gd': {'control': 'Smachd an rèitire',
        'audience': 'Sgrìn an luchd-amhairc',
        'left_plus': 'Clì +1',
        'left_minus': 'Clì -1',
        'swap': 'Suaip',
        'reset': 'Ath-shuidhich an sgòr',
        'edit_names': 'Deasaich na sgiobaidhean',
        'fullscreen': 'Làn-sgrìn',
        'right_minus': 'Deas -1',
        'right_plus': 'Deas +1',
        'start': 'Tòisich an t-àm-gleidhidh',
        'pause': 'Cuir an t-àm-gleidhidh air stad',
        'reset_clock': 'Ath-shuidhich an t-àm-gleidhidh',
        'record': 'Clàraich an geama',
        'settings': 'Roghainnean na farpais',
        'instructions': 'Stiùireadh',
        'language': 'Cànan',
        'about': 'Mu dheidhinn',
        'left_name': 'Ainm na sgioba air an taobh chlì',
        'right_name': 'Ainm na sgioba air an taobh dheas',
        'match_title': 'Tiotal na farpais',
        'current_game': 'Geama làithreach',
        'wins': 'Geamannan a bhuannaicheadh',
        'game': 'Geama {game}',
        'ok': 'Ceart gu leòr',
        'cancel': 'Sguir dheth',
        'yes': 'Tha',
        'no': 'Chan eil',
        'tied': 'Tha na sgòran co-ionann. Chan urrainnear buannaiche a chlàradh.',
        'confirm': 'An clàraichear {winner} mar bhuannaiche geama {game}?\n'
                   'Sgòr: {score}\n'
                   'Gheibh am buannaiche aon gheama a bharrachd, thèid an sgòr ath-shuidheachadh agus '
                   'tòisichidh an ath gheama.',
        'invalid': 'Cuir a-steach tiotal, àireamh gheama dheimhinneach agus àireamh gheamannan buannaichte '
                   'nach eil àicheil.',
        'display_settings': 'Roghainnean taisbeanaidh',
        'display_error': 'Thoir sùil air roghainnean taisbeanaidh Windows.',
        'direction': "Tha clì is deas a' buntainn ri sgrìn smachd an rèitire.",
        'single': 'Modh aon sgrìn',
        'help': 'Ceangail coimpiutair-uchd ri sgrìn a-muigh no telebhisean agus tagh Extend ann an '
                'roghainnean taisbeanaidh Windows.\n'
                'Tha na sgòran air sgrìn an rèitire agus an luchd-amhairc ann an òrdugh mu choinneamh a '
                'chèile agus gan sioncronachadh sa bhad.',
        'shortcuts': "Ath-ghoiridean a' mheur-chlàir",
        'developer': 'Air a leasachadh le Whisker',
        'email': 'Post-d',
        'free': 'Tha am bathar-bog seo ri fhaighinn an-asgaidh.',
        'rights': 'Gach còir glèidhte.',
        'default_left': 'Dùn Èideann',
        'default_right': 'Glaschu',
        'default_title': 'Farpais eadar-sgoile',
        'exit_fullscreen': 'Fàg an làn-sgrìn',
        'confirm_language': 'Atharraich an cànan gu {language}?',
        'team_color': 'Dath pannal na sgioba',
        'browse_image': 'Tagh dealbh…',
        'remove_image': 'Thoir air falbh an dealbh',
        'image_hint': 'Luchdaich suas dealbh de 1920 × 1600 piogsail co-dhiù le co-mheas 6:5.',
        'image_error': 'Cha ghabh an dealbh seo fhosgladh.',
        'announce_final': 'Ainmich am buannaiche deireannach',
        'final_confirm': 'An cuir thu crìoch air an fharpais agus an ainmich thu am buannaiche deireannach?',
        'final_pending': 'Thèid an geama làithreach a chlàradh an toiseach.',
        'final_tied': 'Tha àireamh nan geamannan buannaichte co-ionann. Chan urrainnear buannaiche '
                      'deireannach a dhearbhadh.',
        'final_result': 'Toradh na farpais',
        'champion': 'Curaidh',
        'close_result': 'Dùin an toradh'},
 'br': {'control': 'Stur an tredeog',
        'audience': 'Skramm ar sellerien',
        'left_plus': 'Kleiz +1',
        'left_minus': 'Kleiz -1',
        'swap': 'Eskemm',
        'reset': 'Adderaouekaat ar skor',
        'edit_names': 'Kemmañ ar skipailhoù',
        'fullscreen': 'Skramm leun',
        'right_minus': 'Dehou -1',
        'right_plus': 'Dehou +1',
        'start': "Loc'hañ an amzerier",
        'pause': 'Paouez an amzerier',
        'reset_clock': 'Adderaouekaat an amzerier',
        'record': "Enrollañ ar c'hoari",
        'settings': 'Arventennoù ar genstrivadeg',
        'instructions': 'Titouroù implij',
        'language': 'Yezh',
        'about': 'Diwar-benn',
        'left_name': 'Anv ar skipailh a-gleiz',
        'right_name': 'Anv ar skipailh a-zehou',
        'match_title': 'Titl ar genstrivadeg',
        'current_game': "C'hoari bremanel",
        'wins': "C'hoarioù gounezet",
        'game': "C'hoari {game}",
        'ok': 'Mat eo',
        'cancel': 'Nullañ',
        'yes': 'Ya',
        'no': 'Nann',
        'tied': "Kevatal eo ar skorioù. N'haller ket enrollañ ur gounezer.",
        'confirm': "Enrollañ {winner} evel gounezer ar c'hoari {game}?\n"
                   'Skor: {score}\n'
                   "Ur c'hoari gounezet ouzhpenn a vo, adderaouekaet e vo ar skor ha kroget e vo ar c'hoari "
                   'da-heul.',
        'invalid': "Roit un titl, un niverenn c'hoari pozitivel hag un niver a c'hoarioù gounezet "
                   'nann-negativel.',
        'display_settings': 'Arventennoù diskouez',
        'display_error': 'Gwiriit arventennoù diskouez Windows.',
        'direction': 'Kleiz ha dehou a denn da skramm stur an tredeog.',
        'single': 'Mod ur skramm hepken',
        'help': 'Kevreit un urzhiataer hezoug ouzh ur skramm diavaez pe ur skinwel ha dibabit Extend en '
                'arventennoù diskouez Windows.\n'
                'Diskouezet e vez ar skorioù en urzh eilpennet war skramm an tredeog hag hini ar sellerien, '
                'sinkronelaet war-eeun.',
        'shortcuts': 'Berradennoù klavier',
        'developer': 'Diorroet gant Whisker',
        'email': 'Postel',
        'free': 'Digoust eo ar meziant-mañ.',
        'rights': 'Miret eo an holl wirioù.',
        'default_left': 'Roazhon',
        'default_right': 'Brest',
        'default_title': 'Kenstrivadeg etre skolioù',
        'exit_fullscreen': 'Kuitaat ar skramm leun',
        'confirm_language': 'Kemmañ ar yezh da {language}?',
        'team_color': 'Liv panell ar skipailh',
        'browse_image': 'Dibab ur skeudenn…',
        'remove_image': 'Dilemel ar skeudenn',
        'image_hint': "Pellgasit ur skeudenn 1920 × 1600 piksel d'an nebeutañ gant un davead 6:5.",
        'image_error': "N'haller ket digeriñ ar skeudenn-mañ.",
        'announce_final': 'Embann ar gounezer diwezhañ',
        'final_confirm': 'Echuiñ ar genstrivadeg hag embann ar gounezer diwezhañ?',
        'final_pending': "Enrollet e vo ar c'hoari bremanel da gentañ.",
        'final_tied': "Kevatal eo an niver a c'hoarioù gounezet. N'haller ket termeniñ ur gounezer diwezhañ.",
        'final_result': "Disoc'h ar genstrivadeg",
        'champion': 'Kampion',
        'close_result': "Serriñ an disoc'h"},
 'kw': {'control': 'Renyans an dyvarner',
        'audience': 'Skrin an arvesterion',
        'left_plus': 'Kledh +1',
        'left_minus': 'Kledh -1',
        'swap': 'Chanjya',
        'reset': 'Dhastewlel an skor',
        'edit_names': 'Chanjya bagasow',
        'fullscreen': 'Skrin leun',
        'right_minus': 'Dyghow -1',
        'right_plus': 'Dyghow +1',
        'start': 'Dalleth an termynyer',
        'pause': 'Powes an termynyer',
        'reset_clock': 'Dhastewlel an termynyer',
        'record': 'Rekordya an gwari',
        'settings': 'Settyansow an kesstrif',
        'instructions': 'Kydhlow devnydh',
        'language': 'Yeth',
        'about': 'A-dro dhe',
        'left_name': 'Hanow an bagas kledh',
        'right_name': 'Hanow an bagas dyghow',
        'match_title': 'Titel an kesstrif',
        'current_game': 'Gwari a-lemmyn',
        'wins': 'Gwaris gwaynys',
        'game': 'Gwari {game}',
        'ok': 'Da lowr',
        'cancel': 'Hedhi',
        'yes': 'Ya',
        'no': 'Na',
        'tied': 'Kehaval yw an skoryow. Ny yll gwinner bos rekordys.',
        'confirm': 'Rekordya {winner} avel gwinner gwari {game}?\n'
                   'Skor: {score}\n'
                   'An gwinner a wra kavos unn gwari moy, an skor a vydh dasserghys hag an nessa gwari a wra '
                   'dalleth.',
        'invalid': 'Ynworgh titel, niver gwari posedhek ha niver a waris gwithys na yw negedhek.',
        'display_settings': 'Settyansow an displetyans',
        'display_error': 'Checkya settyansow displetyans Windows.',
        'direction': 'Kledh ha dyghow a berth dhe skrin renyans an dyvarner.',
        'single': 'Mod unn skrin',
        'help': 'Jungh amontyell heles dhe skrin a-ves po pellwolok ha dewis Extend yn settyansow '
                'displetyans Windows.\n'
                'An skoryow a welir yn aray ginves war skrin an dyvarner ha skrin an arvesterion, kesamserys '
                'yn termyn gwir.',
        'shortcuts': 'Berrheansow bysellvord',
        'developer': 'Displegys gans Whisker',
        'email': 'Ebost',
        'free': 'An medhelweyth ma yw proviys heb gost.',
        'rights': 'Oll gwirow gwithys.',
        'default_left': 'Truru',
        'default_right': 'Penzans',
        'default_title': 'Kesstrif ynter-skolyow',
        'exit_fullscreen': 'Gasa an skrin leun',
        'confirm_language': 'Chanjya an yeth dhe {language}?',
        'team_color': 'Liww panel an bagas',
        'browse_image': 'Dewis imach…',
        'remove_image': 'Remova an imach',
        'image_hint': "Ughkarga imach a 1920 × 1600 piksel dhe'n leasa gans kevren 6:5.",
        'image_error': 'Ny yll an imach ma bos ygor.',
        'announce_final': 'Derivas an gwinner diwettha',
        'final_confirm': 'Finya an kesstrif ha derivas an gwinner diwettha?',
        'final_pending': 'An gwari a-lemmyn a vydh rekordys yn kynsa.',
        'final_tied': 'Kehaval yw niver an gwaris gwaynys. Ny yll gwinner diwettha bos ervirys.',
        'final_result': 'Sewyans an kesstrif',
        'champion': 'Kampion',
        'close_result': 'Degea an sewyans'},
 'gv': {'control': 'Reirey yn briw',
        'audience': 'Scaailan yn sleih-arrey',
        'left_plus': 'Toshtal +1',
        'left_minus': 'Toshtal -1',
        'swap': 'Caghlaa',
        'reset': 'Aasoiaghey yn score',
        'edit_names': 'Caghlaa ny fwirranyn',
        'fullscreen': 'Scaailan slane',
        'right_minus': 'Yesh -1',
        'right_plus': 'Yesh +1',
        'start': 'Cur yn towseyr-tim er',
        'pause': 'Cur yn towseyr-tim er scuirr',
        'reset_clock': 'Aasoiaghey yn towseyr-tim',
        'record': 'Recortyssey yn gamman',
        'settings': 'Reihysyn yn cho-hirrey',
        'instructions': 'Oardaghyn',
        'language': 'Çhengey',
        'about': 'Mychione',
        'left_name': 'Ennym y fwirran hoshtal',
        'right_name': 'Ennym y fwirran yesh',
        'match_title': 'Ennym yn cho-hirrey',
        'current_game': 'Gamman roie',
        'wins': 'Gammanyn er nyn gosney',
        'game': 'Gamman {game}',
        'ok': 'Dy mie',
        'cancel': 'Cur ass',
        'yes': 'Ta',
        'no': 'Cha nel',
        'tied': 'Ta ny scorryn corrym. Cha vod cosneyder ve recortysit.',
        'confirm': 'Recortyssey {winner} myr cosneyder gamman {game}?\n'
                   'Score: {score}\n'
                   'Bee gamman cosnit elley ec y chosneyder, bee yn score aasoiet as jean y chied gamman '
                   'elley goaill toshiaght.',
        'invalid': 'Cur stiagh ennym, earroo gamman ny smoo na nhee as earroo gammanyn cosnit nagh vel '
                   'niartal.',
        'display_settings': 'Reihysyn scaailan',
        'display_error': 'Jeeagh er reihysyn scaailan Windows.',
        'direction': 'Ta toshtal as yesh bentyn rish scaailan reirey yn briw.',
        'single': 'Mod un scaailan',
        'help': 'Jean kiangley co-earrooder glioon rish scaailan çheumooie ny çhellveeish as reih Extend '
                'ayns reihysyn scaailan Windows.\n'
                'Ta ny scorryn er scaailan yn briw as scaailan yn sleih-arrey ayns oardagh er-lhiattee as '
                'ayns co-hirrey ec yn un traa.',
        'shortcuts': 'Giareyderyn board ogheryn',
        'developer': 'Jeant magh liorish Whisker',
        'email': 'Post-l',
        'free': 'Ta yn claare shoh ry-gheddyn nastee.',
        'rights': 'Dy chooilley chair er ny reayll.',
        'default_left': 'Doolish',
        'default_right': 'Purt ny hInshey',
        'default_title': 'Co-hirrey eddyr scoillyn',
        'exit_fullscreen': 'Faag yn scaailan slane',
        'confirm_language': 'Caghlaa yn çhengey gys {language}?',
        'team_color': 'Daah panel y fwirran',
        'browse_image': 'Reih jalloo…',
        'remove_image': 'Cur yn jalloo ersooyl',
        'image_hint': 'Jean laadeil seose jalloo jeh 1920 × 1600 pixyl ec y chooid sloo lesh co-earroo 6:5.',
        'image_error': 'Cha vod yn jalloo shoh ve foshlit.',
        'announce_final': "Fockley magh yn cosneyder s'jerree",
        'final_confirm': "Cur jerrey lesh yn cho-hirrey as fockley magh yn cosneyder s'jerree?",
        'final_pending': 'Bee yn gamman roie recortysit hoshiaght.',
        'final_tied': "Ta earroo ny gammanyn cosnit corrym. Cha vod cosneyder s'jerree ve er ny gheddyn.",
        'final_result': 'Eiyrtys yn cho-hirrey',
        'champion': 'Ard-chosneyder',
        'close_result': 'Dooney yn eiyrtys'}})
TRANSLATIONS = {code: TRANSLATIONS[code] for code in LANGUAGE_NAMES}
TRANSLATIONS["ms"].update(default_left="Kuala Lumpur", default_right="Ipoh")


# 路径说明与语言包版本分离，旧版自定义语言 JSON 保持兼容。
BUILTIN_LANGUAGE_COUNT = len(LANGUAGE_NAMES)
LANGUAGE_FOLDER_DISPLAY = r"%LOCALAPPDATA%\Whisker\PhotoScoreboard\Languages"
LANGUAGE_FOLDER_LABELS = {'en': 'Custom language files are saved here (click to open):',
 'zh-TW': '自訂語言檔案儲存位置（點擊下方連結開啟）：',
 'zh-CN': '自定义语言文件保存位置（点击下方链接打开）：',
 'yue': '自訂語言檔案儲存位置（撳下面條連結開啟）：',
 'mn': 'Өөрийн хэлний файлыг энд хадгална (дарж нээнэ):',
 'ja': 'カスタム言語ファイルの保存先（クリックして開く）：',
 'ko': '사용자 지정 언어 파일 저장 위치 (클릭하여 열기):',
 'ms': 'Fail bahasa tersuai disimpan di sini (klik untuk buka):',
 'id': 'File bahasa kustom disimpan di sini (klik untuk membuka):',
 'fil': 'Dito naka-save ang mga pasadyang file ng wika (i-click upang buksan):',
 'vi': 'Tệp ngôn ngữ tùy chỉnh được lưu tại đây (nhấn để mở):',
 'th': 'ไฟล์ภาษาที่กำหนดเองจัดเก็บที่นี่ (คลิกเพื่อเปิด):',
 'my': 'စိတ်ကြိုက် ဘာသာစကားဖိုင်များ သိမ်းထားရာနေရာ (ဖွင့်ရန် နှိပ်ပါ):',
 'lo': 'ບ່ອນເກັບໄຟລ໌ພາສາທີ່ກຳນົດເອງ (ກົດເພື່ອເປີດ):',
 'km': 'ទីតាំងរក្សាទុកឯកសារភាសាផ្ទាល់ខ្លួន (ចុចដើម្បីបើក)៖',
 'jv': 'Berkas basa sing disetel dhewe disimpen ing kene (klik kanggo mbukak):',
 'su': 'Berkas basa pilihan disimpen di dieu (klik pikeun muka):',
 'bn': 'কাস্টম ভাষার ফাইল এখানে সংরক্ষিত হয় (খুলতে ক্লিক করুন):',
 'ne': 'आफूले बनाएका भाषा फाइलहरू यहाँ सुरक्षित हुन्छन् (खोल्न क्लिक गर्नुहोस्):',
 'hi': 'कस्टम भाषा फ़ाइलें यहाँ सहेजी जाती हैं (खोलने के लिए क्लिक करें):',
 'bho': 'अपना बनावल भाषा फाइल इहाँ सहेजल जाला (खोले खातिर क्लिक करीं):',
 'or': 'ନିଜସ୍ୱ ଭାଷା ଫାଇଲ୍ ଏଠାରେ ସଞ୍ଚୟ ହୁଏ (ଖୋଲିବା ପାଇଁ କ୍ଲିକ୍ କରନ୍ତୁ):',
 'mr': 'सानुकूल भाषा फाइल्स येथे जतन होतात (उघडण्यासाठी क्लिक करा):',
 'gu': 'કસ્ટમ ભાષાની ફાઇલો અહીં સંગ્રહાય છે (ખોલવા ક્લિક કરો):',
 'pa-Guru': 'ਕਸਟਮ ਭਾਸ਼ਾ ਫਾਈਲਾਂ ਇੱਥੇ ਸੁਰੱਖਿਅਤ ਹੁੰਦੀਆਂ ਹਨ (ਖੋਲ੍ਹਣ ਲਈ ਕਲਿੱਕ ਕਰੋ):',
 'pa-Arab': 'اپنی بنائی زبان دیاں فائلاں اتھے محفوظ ہوندیاں نیں (کھولن لئی کلک کرو):',
 'ur': 'حسب ضرورت زبان کی فائلیں یہاں محفوظ ہوتی ہیں (کھولنے کے لیے کلک کریں):',
 'te': 'అనుకూల భాషా ఫైళ్లు ఇక్కడ సేవ్ అవుతాయి (తెరవడానికి క్లిక్ చేయండి):',
 'kn': 'ಕಸ್ಟಮ್ ಭಾಷಾ ಫೈಲ್\u200cಗಳನ್ನು ಇಲ್ಲಿ ಉಳಿಸಲಾಗುತ್ತದೆ (ತೆರೆಯಲು ಕ್ಲಿಕ್ ಮಾಡಿ):',
 'ml': 'ഇഷ്ടാനുസൃത ഭാഷാ ഫയലുകൾ ഇവിടെ സൂക്ഷിക്കുന്നു (തുറക്കാൻ ക്ലിക്ക് ചെയ്യുക):',
 'ta': 'தனிப்பயன் மொழிக் கோப்புகள் இங்கே சேமிக்கப்படும் (திறக்க கிளிக் செய்யவும்):',
 'si': 'අභිරුචි භාෂා ගොනු මෙහි සුරකිනු ලැබේ (විවෘත කිරීමට ක්ලික් කරන්න):',
 'kk': 'Пайдаланушы тілінің файлдары осында сақталады (ашу үшін басыңыз):',
 'ky': 'Ыңгайлаштырылган тил файлдары бул жерде сакталат (ачуу үчүн басыңыз):',
 'uz': 'Maxsus til fayllari shu yerda saqlanadi (ochish uchun bosing):',
 'tg': 'Файлҳои забони фармоишӣ ин ҷо нигоҳ дошта мешаванд (барои кушодан пахш кунед):',
 'tk': 'Ýörite dil faýllary şu ýerde saklanýar (açmak üçin basyň):',
 'ps': 'د خپلې ژبې فایلونه دلته ساتل کېږي (د پرانیستلو لپاره کلیک وکړئ):',
 'prs': 'فایل\u200cهای زبان سفارشی در اینجا ذخیره می\u200cشوند (برای باز کردن کلیک کنید):',
 'fa': 'فایل\u200cهای زبان سفارشی در اینجا ذخیره می\u200cشوند (برای باز کردن کلیک کنید):',
 'az': 'Fərdi dil faylları burada saxlanılır (açmaq üçün klikləyin):',
 'hy': 'Անհատական լեզվի ֆայլերը պահվում են այստեղ (բացելու համար սեղմեք)։',
 'ka': 'მორგებული ენის ფაილები აქ ინახება (გასახსნელად დააწკაპუნეთ):',
 'ku': 'Pelên zimanên taybet li vir têne tomarkirin (ji bo vekirinê bitikînin):',
 'ckb': 'پەڕگەکانی زمانی تایبەتمەند لێرە پاشەکەوت دەکرێن (بۆ کردنەوە کلیک بکە):',
 'tr': 'Özel dil dosyaları burada saklanır (açmak için tıklayın):',
 'ar': 'تُحفظ ملفات اللغة المخصصة هنا (انقر للفتح):',
 'he': 'קובצי שפה מותאמים אישית נשמרים כאן (לחצו לפתיחה):',
 'ru': 'Файлы пользовательских языков хранятся здесь (нажмите, чтобы открыть):',
 'uk': 'Файли власних мов зберігаються тут (натисніть, щоб відкрити):',
 'pl': 'Pliki własnych języków są zapisywane tutaj (kliknij, aby otworzyć):',
 'cs': 'Soubory vlastních jazyků se ukládají zde (kliknutím otevřete):',
 'sk': 'Súbory vlastných jazykov sa ukladajú tu (kliknutím otvoríte):',
 'hu': 'Az egyéni nyelvi fájlok itt találhatók (kattintson a megnyitáshoz):',
 'ro': 'Fișierele de limbă personalizate sunt salvate aici (faceți clic pentru a deschide):',
 'bg': 'Файловете на персонализираните езици се запазват тук (натиснете, за да отворите):',
 'lt': 'Pasirinktinių kalbų failai saugomi čia (spustelėkite norėdami atverti):',
 'lv': 'Pielāgoto valodu faili tiek glabāti šeit (noklikšķiniet, lai atvērtu):',
 'et': 'Kohandatud keelefailid salvestatakse siia (avamiseks klõpsake):',
 'fi': 'Mukautetut kielitiedostot tallennetaan tänne (avaa napsauttamalla):',
 'sv': 'Anpassade språkfiler sparas här (klicka för att öppna):',
 'nb': 'Tilpassede språkfiler lagres her (klikk for å åpne):',
 'da': 'Tilpassede sprogfiler gemmes her (klik for at åbne):',
 'is': 'Sérsniðnar tungumálaskrár eru vistaðar hér (smelltu til að opna):',
 'de': 'Benutzerdefinierte Sprachdateien werden hier gespeichert (zum Öffnen klicken):',
 'fr': 'Les fichiers de langue personnalisés sont enregistrés ici (cliquez pour ouvrir) :',
 'nl': 'Aangepaste taalbestanden worden hier opgeslagen (klik om te openen):',
 'ga': 'Sábháiltear comhaid teanga shaincheaptha anseo (cliceáil lena n-oscailt):',
 'cy': 'Cedwir ffeiliau iaith addasedig yma (cliciwch i agor):',
 'gd': 'Tha faidhlichean cànain gnàthaichte gan sàbhaladh an seo (briog gus fosgladh):',
 'br': 'Enrollañ a reer ar restroù yezh personelaet amañ (klikit evit digeriñ):',
 'kw': 'Restrennow yeth personel a vydh gwithys omma (klyckya rag ygeri):',
 'gv': 'Ta coadanyn çhengey cadjinagh er nyn sauail ayns shoh (click dy osley):',
 'sl': 'Datoteke jezikov po meri so shranjene tukaj (kliknite za odpiranje):',
 'hr': 'Datoteke prilagođenih jezika spremaju se ovdje (kliknite za otvaranje):',
 'sr': 'Датотеке прилагођених језика чувају се овде (кликните за отварање):',
 'mk': 'Датотеките за приспособени јазици се зачувуваат тука (кликнете за отворање):',
 'sq': 'Skedarët e gjuhëve të personalizuara ruhen këtu (klikoni për të hapur):',
 'el': 'Τα αρχεία προσαρμοσμένων γλωσσών αποθηκεύονται εδώ (κάντε κλικ για άνοιγμα):',
 'it': 'I file delle lingue personalizzate vengono salvati qui (fai clic per aprire):',
 'ca': "Els fitxers d'idioma personalitzats es desen aquí (feu clic per obrir):",
 'es': 'Los archivos de idiomas personalizados se guardan aquí (haz clic para abrir):',
 'pt': 'Os ficheiros de idiomas personalizados são guardados aqui (clique para abrir):',
 'so': 'Faylasha luqadda la habeeyey halkan ayaa lagu kaydiyaa (guji si aad u furto):',
 'am': 'ብጁ የቋንቋ ፋይሎች እዚህ ይቀመጣሉ (ለመክፈት ጠቅ ያድርጉ):',
 'om': "Faayiloonni afaanii qindaa'an asitti kuufamu (banuuf cuqaasi):",
 'sw': 'Faili za lugha maalum huhifadhiwa hapa (bofya ili kufungua):',
 'rw': "Dosiye z'indimi wihitiyemo zibikwa hano (kanda kugira ngo ufungure):",
 'mg': 'Tehirizina eto ny rakitra fiteny namboarina (tsindrio hanokafana):',
 'ln': 'Bafichye ya minoko oyo obongisi ebombami awa (finá mpo na kofungola):',
 'ha': 'Ana adana fayilolin harshe na musamman a nan (danna don buɗewa):',
 'ff': 'Fiilde ɗemɗe labaaɗe mooftete ɗoo (ɗoɓɓu ngam udditde):',
 'yo': 'Àwọn fáìlì èdè àdáni wà níbí (tẹ láti ṣí):',
 'ig': 'A na-echekwa faịlụ asụsụ ahaziri ebe a (pịa iji mepee):',
 'sn': 'Mafaira emitauro yakagadzirirwa anochengetwa pano (tinya kuti uvhure):',
 'zu': 'Amafayela ezilimi ezenziwe ngokwezifiso agcinwa lapha (chofoza ukuze uvule):',
 'af': 'Pasgemaakte taallêers word hier gestoor (klik om oop te maak):',
 'pt-BR': 'Os arquivos de idiomas personalizados são salvos aqui (clique para abrir):',
 'qu': "Kikiyki simi khipukuna kaypi waqaychasqa (kichanapaq ñit'iy):",
 'ay': "Juma wakicht'at aru archivonakax akan imatawa ( jist'arañatak likt'am):",
 'gn': "Ñe'ẽ emohendapyre marandurenda oñeñongatu ko'ápe (eikutu eipe'a hag̃ua):",
 'yua': "Le archivos ti' le t'aan ku yéeyalo' ku líik'sa'al waye' (píik' utia'al a je'ik):",
 'ht': 'Fichye lang pèsonalize yo anrejistre isit la (klike pou ouvri):',
 'tpi': 'Ol fail bilong tokples yu yet i putim i stap hia (klik bilong opim):',
 'pis': 'Olketa fael bilong languis wea iu setim stap hia (klik for openem):',
 'bi': 'Ol fael blong lanwis we yu mekem oli stap long ples ia (klik blong openem):',
 'fj': 'Na faile ni vosa o sa vakarautaka e maroroi eke (tabaka me dolava):',
 'gil': 'Taian beeba n te taetae ae ko karaoia a kawakin ikai (taetae n kauka):',
 'mi': 'Kei konei ngā kōnae reo ritenga (pāwhiritia hei whakatuwhera):',
 'to': 'ʻOku tauhi heni ʻa e ngaahi faile lea kuo ke faʻu (lomi ke fakaava):',
 'sm': "E teu iinei faila o gagana fa'apitoa (kiliki e tatala):",
 'ty': 'Tei ô nei te mau putu parau reo i faanahonahohia (pata no te iriti):',
 'haw': 'Mālama ʻia nā waihona ʻōlelo i hoʻopilikino ʻia ma ʻaneʻi (kaomi e wehe):',
 'eo': 'Propraj lingvodosieroj estas konservataj ĉi tie (alklaku por malfermi):'}

def language_pack_directory():
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "Whisker" / "PhotoScoreboard" / "Languages"


# 自定义语言包为纯 UTF-8 JSON 数据，不执行任何外部代码。
LANGUAGE_PACK_FORMAT = "whisker-language-pack"
LANGUAGE_PACK_VERSION = 1
LANGUAGE_PACK_MAX_BYTES = 1024 * 1024
LANGUAGE_PACK_ID = re.compile(r"custom-[0-9a-f]{32}")
FORMATTER = string.Formatter()
FORMATTED_LANGUAGE_KEYS = {"confirm", "game", "confirm_language"}
RTL_LANGUAGE_CODES = {"ar", "ur", "fa", "prs", "ps", "ckb", "pa-Arab", "he"}


class LanguagePackError(ValueError):
    pass


def validate_translation(key, value):
    """检查字段类型、大小及动态参数；空白字段自动使用内置英文。"""
    if key not in TRANSLATIONS["en"]:
        raise LanguagePackError(f"Unknown translation field: {key}")
    if not isinstance(value, str):
        raise LanguagePackError(f"{key}: text is required.")
    value = value.strip()
    if not value:
        return ""
    limit = 120 if key in ("default_left", "default_right") else (3000 if len(TRANSLATIONS["en"][key]) > 75 or key in ("confirm", "help") else 240)
    if len(value) > limit or any((unicodedata.category(c) == "Cs" or (unicodedata.category(c) == "Cc" and c not in "\n\t")) for c in value):
        raise LanguagePackError(f"{key}: text is too long or contains invalid control characters.")
    if key in ("default_left", "default_right", "default_title") and ("\n" in value or "\t" in value):
        raise LanguagePackError(f"{key}: use a single-line name.")
    if key in FORMATTED_LANGUAGE_KEYS:
        expected = sorted(f for _, f, _, _ in FORMATTER.parse(TRANSLATIONS["en"][key]) if f is not None)
        try:
            found = []
            for _, field, spec, conversion in FORMATTER.parse(value):
                if field is not None:
                    if field not in expected or spec or conversion:
                        raise ValueError()
                    found.append(field)
            if sorted(found) != expected:
                raise ValueError()
        except ValueError:
            fields = ", ".join("{" + f + "}" for f in expected)
            raise LanguagePackError(f"{key}: keep the required placeholders exactly once: {fields}.")
    return value


# Four legacy About/identity fields are kept in the JSON schema for backward
# compatibility, but never exposed as editable translation rows.
HIDDEN_LANGUAGE_EDITOR_KEYS = frozenset(("developer", "email", "free", "rights"))
PROTECTED_PLACEHOLDER_NAMES = {
    "game": ("Game number", "局數", "局数"),
    "winner": ("Winning team", "勝方隊名", "胜方队名"),
    "score": ("Score", "比分", "比分"),
    "language": ("Language name", "語言名稱", "语言名称"),
}


def split_protected_template(key, value):
    """Convert a validated template into independent literal segments and locked tokens."""
    if key not in FORMATTED_LANGUAGE_KEYS:
        raise LanguagePackError("This field has no protected placeholders.")
    clean = validate_translation(key, value or "") or TRANSLATIONS["en"][key]
    parts, fields = [""], []
    for literal, field, _, _ in FORMATTER.parse(clean):
        parts[-1] += literal
        if field is not None:
            fields.append(field)
            parts.append("")
    return parts, fields


def compose_protected_template(key, parts, fields):
    """Only the program assembles format tokens; user fragments are always literal text."""
    if key not in FORMATTED_LANGUAGE_KEYS:
        raise LanguagePackError("This field has no protected placeholders.")
    _, required = split_protected_template(key, TRANSLATIONS["en"][key])
    if len(parts) != len(fields) + 1 or sorted(fields) != sorted(required):
        raise LanguagePackError("Protected values must each occur exactly once.")
    if any(not isinstance(part, str) for part in parts):
        raise LanguagePackError("Translation fragments must be text.")
    def escaped(text):
        return text.replace("{", "{{").replace("}", "}}")
    result = escaped(parts[0])
    for field, part in zip(fields, parts[1:]):
        result += "{" + field + "}" + escaped(part)
    return validate_translation(key, result)


class ProtectedTemplateEditor:
    """Inline literal text fields separated by read-only, orderable token labels.

    No raw dynamic template is ever placed into an editable widget. The
    read-only selector reorders the tokens; users edit the text around them.
    """
    def __init__(self, parent, key, value, translate, family):
        self.key = key
        self.translate = translate
        self.callback = None
        self.updating = False
        self.justify = "left"
        _, standard = split_protected_template(key, TRANSLATIONS["en"][key])
        self.orders = list(permutations(standard))
        self.frame = ttk.Frame(parent, padding=(5, 4))
        self.frame.protected_template_editor = self
        self.fallback = tk.BooleanVar(master=self.frame, value=not bool(value.strip()))
        self.fallback_button = ttk.Checkbutton(
            self.frame, text=translate("Use English fallback", "使用英文預設譯文", "使用英文默认译文"),
            variable=self.fallback, command=self._notify)
        self.fallback_button.pack(anchor="w", pady=(0, 3))
        self.fallback_button.bind("<Return>", lambda e: (self.fallback_button.invoke(), "break")[1])
        self.focusables = [self.fallback_button]
        self.order_selector = None
        if len(standard) > 1:
            ttk.Label(self.frame, text=translate("Protected value order", "動態資料排列順序", "动态资料排列顺序")).pack(anchor="w")
            self.order_selector = ttk.Combobox(
                self.frame, state="readonly", width=1,
                values=[" → ".join(self._name(field) for field in order) for order in self.orders])
            self.order_selector.pack(fill="x", pady=(2, 4))
            self.order_selector.current(0)
            self.order_selector.bind("<<ComboboxSelected>>", self._reorder)
            self.focusables.append(self.order_selector)

        self.segments, self.tokens = [], []
        self.order = tuple(standard)
        for index in range(len(standard) + 1):
            field = tk.Text(self.frame, height=2 if key == "confirm" else 1,
                            width=1, wrap="word", font=(family, 10),
                            undo=True, relief="solid", bd=1)
            field.pack(fill="x", pady=2)
            self.segments.append(field)
            self.focusables.append(field)
            if index < len(standard):
                # A label (not a textbox) cannot be selected, edited, or removed.
                token = tk.Label(self.frame, bg="#D8ECF8", fg="#17456B",
                                 font=(family, 10, "bold"), padx=8, pady=3)
                token.pack(anchor="w", padx=3, pady=1)
                self.tokens.append(token)
        self.set(value)
        for field in self.segments:
            field.bind("<<Modified>>", self._modified, add="+")

    def _name(self, field):
        return self.translate(*PROTECTED_PLACEHOLDER_NAMES[field])

    def _paint_tokens(self):
        prefix = self.translate("Locked", "已鎖定", "已锁定")
        for widget, field in zip(self.tokens, self.order):
            widget.configure(text=f"{prefix} · {self._name(field)}")

    def _notify(self):
        if self.callback is not None and not self.updating:
            self.callback()

    def _modified(self, event):
        field = event.widget
        if field.edit_modified():
            field.edit_modified(False)
            if self.justify == "right":
                field.tag_add("protected-direction", "1.0", "end")
            if not self.updating:
                self.fallback.set(False)
                self._notify()

    def _reorder(self, event=None):
        index = self.order_selector.current()
        if 0 <= index < len(self.orders):
            self.order = self.orders[index]
            self._paint_tokens()
            if not self.updating:
                self.fallback.set(False)
                self._notify()

    def set(self, value):
        parts, fields = split_protected_template(self.key, value)
        self.updating = True
        try:
            self.order = tuple(fields)
            self.fallback.set(not bool(value.strip()))
            if self.order_selector is not None:
                self.order_selector.current(self.orders.index(self.order))
            for field, part in zip(self.segments, parts):
                field.delete("1.0", "end")
                field.insert("1.0", part)
                field.edit_modified(False)
                # Reset undo history: Restore Defaults is not an incomplete edit.
                field.edit_reset()
            self._paint_tokens()
            self.set_direction(self.justify)
        finally:
            self.updating = False

    def get(self):
        if self.fallback.get():
            return ""
        return compose_protected_template(self.key,
            [field.get("1.0", "end-1c") for field in self.segments], self.order)

    def set_direction(self, justify):
        self.justify = justify
        for field in self.segments:
            field.tag_configure("protected-direction", justify=justify)
            field.tag_add("protected-direction", "1.0", "end")


def validate_language_pack(data):
    if not isinstance(data, dict) or data.get("format") != LANGUAGE_PACK_FORMAT or type(data.get("version")) is not int or data["version"] != LANGUAGE_PACK_VERSION:
        raise LanguagePackError("Unsupported language pack format or version.")
    allowed = {"format", "version", "name", "base", "direction", "translations"}
    if set(data) - allowed:
        raise LanguagePackError("Unrecognized language pack metadata.")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80 or any(unicodedata.category(c) in ("Cc", "Cs") for c in name):
        raise LanguagePackError("Enter a language name (1–80 characters, single line).")
    base = data.get("base", "en")
    direction = data.get("direction", "ltr")
    if not isinstance(base, str) or base not in TRANSLATIONS:
        raise LanguagePackError("Unknown reference language.")
    if direction not in ("ltr", "rtl"):
        raise LanguagePackError("Text direction must be ltr or rtl.")
    values = data.get("translations")
    if not isinstance(values, dict):
        raise LanguagePackError("A translations object is required.")
    clean = {}
    for key, value in values.items():
        value = validate_translation(key, value)
        if value:
            clean[key] = value
    return {"format": LANGUAGE_PACK_FORMAT, "version": LANGUAGE_PACK_VERSION,
            "name": name.strip(), "base": base, "direction": direction,
            "translations": clean}


def new_language_pack(name="", base="en", values=None, direction=None):
    return {"format": LANGUAGE_PACK_FORMAT, "version": LANGUAGE_PACK_VERSION,
            "name": name, "base": base, "direction": direction or ("rtl" if base in RTL_LANGUAGE_CODES else "ltr"),
            "translations": dict(values or {})}


def read_language_pack(path):
    def reject_duplicates(items):
        result = {}
        for k, v in items:
            if k in result:
                raise LanguagePackError(f"Duplicate JSON key: {k}")
            result[k] = v
        return result
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(LANGUAGE_PACK_MAX_BYTES + 1)
        if len(raw) > LANGUAGE_PACK_MAX_BYTES:
            raise LanguagePackError("Language pack exceeds the 1 MB limit.")
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=reject_duplicates)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise LanguagePackError("Invalid UTF-8 JSON language pack.") from exc
    return validate_language_pack(data)


def write_language_pack(path, pack):
    """原子写入：磁盘错误时保留原文件，避免写到一半破坏语言包。"""
    cleaned = validate_language_pack(pack)
    payload = (json.dumps(cleaned, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(payload) > LANGUAGE_PACK_MAX_BYTES:
        raise LanguagePackError("Language pack exceeds the 1 MB limit.")
    path = Path(path)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".whisker-", suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


class LanguagePackStore:
    """每用户独立资料目录；保持内置语言的字典不变。"""
    def __init__(self, directory=None):
        if directory is None:
            directory = language_pack_directory()
        self.directory = Path(directory)
        self.packs = {}
        self.labels = {}
        self.skipped = 0
        self.load()

    def load(self):
        self.packs.clear()
        self.labels.clear()
        self.skipped = 0
        try:
            files = sorted(self.directory.glob("custom-*.json"))
        except OSError:
            self.skipped += 1
            return
        for path in files:
            if not LANGUAGE_PACK_ID.fullmatch(path.stem):
                continue
            try:
                pack = read_language_pack(path)
                if not self.name_available(pack["name"]):
                    pack["name"] = self.unique_name(pack["name"])
                self._register(path.stem, pack)
            except (OSError, LanguagePackError):
                self.skipped += 1

    def _register(self, code, pack):
        self.packs[code] = pack
        self.labels[code] = {**TRANSLATIONS["en"], **pack["translations"]}

    def name_available(self, name, exclude=None):
        names = list(LANGUAGE_NAMES.values()) + [p["name"] for c, p in self.packs.items() if c != exclude]
        return name.casefold() not in {n.casefold() for n in names}

    def unique_name(self, name):
        if self.name_available(name):
            return name
        i = 2
        while True:
            suffix = f" ({i})"
            candidate = name[:80-len(suffix)] + suffix
            if self.name_available(candidate):
                return candidate
            i += 1

    def save(self, data, code=None):
        pack = validate_language_pack(data)
        if code is not None and code not in self.packs:
            raise LanguagePackError("This custom language no longer exists.")
        if not self.name_available(pack["name"], exclude=code):
            raise LanguagePackError("This language name already exists. Choose a different name.")
        code = code or ("custom-" + uuid.uuid4().hex)
        self.directory.mkdir(parents=True, exist_ok=True)
        write_language_pack(self.directory / (code + ".json"), pack)
        self._register(code, pack)
        return code

    def import_file(self, path):
        pack = read_language_pack(path)
        pack["name"] = self.unique_name(pack["name"])
        return self.save(pack)

    def export_file(self, code, path):
        if code in self.packs:
            pack = self.packs[code]
        elif code in TRANSLATIONS:
            pack = new_language_pack(LANGUAGE_NAMES[code], code, TRANSLATIONS[code])
        else:
            raise LanguagePackError("Language not found.")
        write_language_pack(path, pack)

    def delete(self, code):
        if code not in self.packs:
            raise LanguagePackError("Custom language not found.")
        (self.directory / (code + ".json")).unlink()
        del self.packs[code]
        del self.labels[code]


# 第二荧幕：0 为主荧幕，1 为首个非主荧幕。
SECONDARY_MONITOR_INDEX = 1


@dataclass(frozen=True)
class Monitor:
    x: int
    y: int
    width: int
    height: int
    primary: bool = False


def enable_dpi_awareness():
    """在建立 Tk 窗口前启用 Windows 多荧幕 DPI 支持。"""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        f = user32.SetProcessDpiAwarenessContext
        f.argtypes = [ctypes.c_void_p]
        f.restype = wintypes.BOOL
        if f(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    # 兼容旧版 Windows。
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def get_monitors(root):
    """取得 Windows 扩展桌面的真实坐标，包括负坐标。"""
    fallback = [Monitor(0, 0, root.winfo_screenwidth(),
                        root.winfo_screenheight(), True)]
    if sys.platform != "win32":
        return fallback

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    user32 = ctypes.windll.user32
    monitor_info = user32.GetMonitorInfoW
    monitor_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
    monitor_info.restype = wintypes.BOOL
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
        ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    monitors = []

    @callback_type
    def callback(handle, hdc, rect, data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        if monitor_info(handle, ctypes.byref(info)):
            r = info.rcMonitor
            monitors.append(Monitor(
                r.left, r.top, r.right - r.left, r.bottom - r.top,
                bool(info.dwFlags & 1)))
        return True

    enum = user32.EnumDisplayMonitors
    enum.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                     callback_type, wintypes.LPARAM]
    enum.restype = wintypes.BOOL
    if not enum(None, None, callback, 0) or not monitors:
        return fallback
    unique = {}
    for monitor in sorted(monitors, key=lambda m: (not m.primary, m.x, m.y)):
        unique.setdefault((monitor.x, monitor.y), monitor)
    return list(unique.values())


def position_window(window, monitor, fullscreen):
    """把窗口放入指定显示器，Windows 原生坐标支持副屏位于左侧。"""
    if fullscreen:
        width, height = monitor.width, monitor.height
    else:
        width = max(1, min(1100, int(monitor.width * 0.85)))
        height = max(1, min(740, int(monitor.height * 0.78)))
    x = monitor.x + (monitor.width - width) // 2
    y = monitor.y + (monitor.height - height) // 2

    if sys.platform != "win32":
        window.attributes("-fullscreen", fullscreen)
        if not fullscreen:
            window.geometry(f"{width}x{height}+{x}+{y}")
        return

    # 先退出全屏，再移动到目标显示器，然后进入全屏。
    # Tk 在进入全屏时会根据窗口当前所在的显示器选定显示区域。
    window.attributes("-fullscreen", False)
    # 从正常最大化的胜利画面退出时，先恢复普通窗口再应用目标几何。
    if window.state() == "zoomed":
        window.state("normal")
    window.update_idletasks()
    window.geometry(f"{width}x{height}")
    window.update_idletasks()
    user32 = ctypes.windll.user32
    ancestor = user32.GetAncestor
    ancestor.argtypes = [wintypes.HWND, wintypes.UINT]
    ancestor.restype = wintypes.HWND
    move = user32.SetWindowPos
    move.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int,
                     ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    move.restype = wintypes.BOOL

    def apply_position():
        hwnd = ancestor(window.winfo_id(), 2) or window.winfo_id()
        # SWP_NOZORDER | SWP_NOACTIVATE
        if not move(hwnd, None, x, y, width, height, 0x0014):
            raise OSError("不能将窗口移动到指定显示器")

    apply_position()
    if fullscreen:
        window.attributes("-fullscreen", True)
        window.update_idletasks()
        apply_position()



def position_result_window(window, monitor):
    """Windows 主窗口胜利画面为正常最大化，保留系统最小化及任务栏管理。
    非 Windows 仍使用原全屏模式。绝不设置永久置顶。
    """
    if sys.platform != "win32":
        position_window(window, monitor, True)
        return
    window.attributes("-fullscreen", False)
    window.attributes("-topmost", False)
    if window.state() != "normal":
        window.state("normal")
    position_window(window, monitor, False)
    window.state("zoomed")


def position_audience_result_window(window, monitor):
    """观众端覆盖副屏完整区域（含任务栏），不永久置顶、不改变系统任务栏设置。"""
    window.attributes("-topmost", False)
    position_window(window, monitor, True)


@dataclass
class Scoreboard:
    left_name: str = LEFT_NAME
    right_name: str = RIGHT_NAME
    left_score: int = LEFT_SCORE
    right_score: int = RIGHT_SCORE
    left_games: int = 0
    right_games: int = 0
    game: int = 1
    title: str = MATCH_TITLE
    left_color: str = LEFT_COLOR
    right_color: str = RIGHT_COLOR
    left_image: Optional[Image.Image] = None
    right_image: Optional[Image.Image] = None

    def change(self, side: str, amount: int) -> None:
        if side == "left":
            self.left_score = max(0, self.left_score + amount)
        elif side == "right":
            self.right_score = max(0, self.right_score + amount)

    def reset(self) -> None:
        self.left_score = self.right_score = 0

    def swap(self) -> None:
        self.left_name, self.right_name = self.right_name, self.left_name
        self.left_score, self.right_score = self.right_score, self.left_score
        self.left_games, self.right_games = self.right_games, self.left_games
        self.left_color, self.right_color = self.right_color, self.left_color
        self.left_image, self.right_image = self.right_image, self.left_image

    def teams(self, mirrored=False):
        """显示顺序与数据始终同步；颜色随显示方左右反转。"""
        teams = (
            (self.left_name, self.left_score, self.left_games, self.left_color),
            (self.right_name, self.right_score, self.right_games, self.right_color),
        )
        return teams[::-1] if mirrored else teams

    def team_images(self, mirrored=False):
        images = (self.left_image, self.right_image)
        return images[::-1] if mirrored else images

    def projected_final_wins(self):
        """如本局已分出胜负，则在宣布最终胜方时将本局计入一次。"""
        return (self.left_games + int(self.left_score > self.right_score),
                self.right_games + int(self.right_score > self.left_score))

    def finish_game(self):
        """按当前比分记录赢局，并开启下一局；平分时不处理。"""
        if self.left_score == self.right_score:
            return False
        if self.left_score > self.right_score:
            self.left_games += 1
        else:
            self.right_games += 1
        self.game += 1
        self.reset()
        return True

    def rows(self):
        """与原 Excel A1:B4 相同的四行数据。"""
        return (
            (self.left_name, self.right_name),
            (self.left_score, self.right_score),
            (self.right_name, self.left_name),
            (self.right_score, self.left_score),
        )


class MatchClock:
    def __init__(self):
        self.accumulated = 0.0
        self.started = None

    @property
    def running(self):
        return self.started is not None

    def seconds(self):
        return int(self.accumulated + (time.monotonic() - self.started
                   if self.running else 0.0))

    def toggle(self):
        if self.running:
            self.accumulated += time.monotonic() - self.started
            self.started = None
        else:
            self.started = time.monotonic()

    def reset(self):
        self.accumulated = 0.0
        self.started = None

    def text(self):
        seconds = self.seconds()
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


class VictoryAnimation:
    """同一时间轴驱动两个显示端，持续闪烁及循环飘落，关闭窗口才停止。"""
    FRAME_MS = 50
    FLASH_PERIOD = 1.0

    def __init__(self, scheduler, update, clock=None):
        self.scheduler = scheduler
        self.update = update
        self.clock = clock or time.monotonic
        self.active = False
        self.elapsed = 0.0
        self.running = False
        self.started = None
        self.job = None

    def start(self):
        self.cancel()
        self.running = True
        self.started = self.clock()
        self._tick()

    def _tick(self):
        self.job = None
        if not self.running:
            return
        self.elapsed = max(0.0, self.clock() - self.started)
        self.active = self.elapsed % self.FLASH_PERIOD < self.FLASH_PERIOD / 2
        self.update(self.active, self.elapsed)
        if self.running:
            self.job = self.scheduler.after(self.FRAME_MS, self._tick)

    def cancel(self):
        self.running = False
        if self.job is not None:
            try:
                self.scheduler.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None
        self.active = False


CELEBRATION_PARTICLE_COUNT = 40


def celebration_particle(index, elapsed, width, height):
    """固定种子式参数：循环落下、轻微摆动、柔和明暗变化；两屏按比例同步。"""
    side = -1 if index < CELEBRATION_PARTICLE_COUNT // 2 else 1
    i = index % (CELEBRATION_PARTICLE_COUNT // 2)
    phase = ((i * 17 + (3 if side == 1 else 0)) % 23) / 23
    speed = 0.09 + (i % 5) * 0.018
    progress = (phase + elapsed * speed) % 1.0
    # 只在画面两侧飘落，避免遮挡队名和比分。
    inset = 0.055 + (i * 13 % 17) / 340
    sway = 0.009 * math.sin(elapsed * 0.8 + i * 1.7)
    x_fraction = inset + sway if side == -1 else 1 - inset - sway
    x = width * x_fraction
    y = height * (0.035 + progress * 0.93)
    d = max(1.0, min(width, height) * (0.0023 + (i % 4) * 0.00065))
    # 在循环首尾渐隐；各粒子的亮暗不同步，不产生整屏骤闪。
    fade = min(1.0, progress / 0.10, (1.0 - progress) / 0.10)
    twinkle = 0.56 + 0.32 * math.sin(elapsed * 2.4 + i * 1.9 + side)
    opacity = max(0.0, fade * twinkle)
    base = (10, 21, 38)
    palette = ((231, 198, 117), (100, 139, 176), (190, 155, 88))
    target = palette[(i + (1 if side == 1 else 0)) % len(palette)]
    rgb = [round(a + (b - a) * opacity) for a, b in zip(base, target)]
    color = "#" + "".join(f"{c:02X}" for c in rgb)
    return (x, y-d, x+d, y, x, y+d, x-d, y), color


def lifecycle_log(message):
    """记录程序启动及退出阶段；不记录队名、比分、支付或用户资料。"""
    try:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "state")
        path = Path(base) / "Whisker" / "PhotoScoreboard" / "shutdown.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        # 日志有大小上限；避免长期累积。
        if path.exists() and path.stat().st_size > 256 * 1024:
            path.write_text("", encoding="utf-8")
        with path.open("a", encoding="utf-8") as log:
            log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} PID={os.getpid()} {message}\n")
    except OSError:
        # 日志无法写入时不能妨碍正常运行或退出。
        pass


def shutdown_watchdog():
    """仅在用户明确退出后启用；正常退出时守护线程不会阻止进程结束。"""
    time.sleep(10)
    lifecycle_log("shutdown timeout; terminating own application process")
    os._exit(1)


class WindowsSingleInstance:
    """以 Windows 命名互斥量确保一份程序；事件通知原实例恢复窗口。
    不写锁文件，不联网，不终止其他进程，退出后系统自动回收句柄。
    """
    def __init__(self):
        self.kernel = None
        self.mutex = None
        self.event = None
        self.primary = True
        if sys.platform != "win32":
            return
        k = self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        for func, args, result in (
            ("CreateEventW", [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            ("CreateMutexW", [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            ("SetEvent", [wintypes.HANDLE], wintypes.BOOL),
            ("WaitForSingleObject", [wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD),
            ("CloseHandle", [wintypes.HANDLE], wintypes.BOOL),
        ):
            f = getattr(k, func)
            f.argtypes, f.restype = args, result
        try:
            # 先创建自动复位事件，避免第一次启动初始化时错过唤醒。
            self.event = k.CreateEventW(None, False, False,
                r"Local\Whisker.PhotoScoreboard.5bee362c.Activate")
            if not self.event:
                raise ctypes.WinError(ctypes.get_last_error())
            ctypes.set_last_error(0)
            self.mutex = k.CreateMutexW(None, False,
                r"Local\Whisker.PhotoScoreboard.5bee362c.Instance")
            error = ctypes.get_last_error()
            if not self.mutex:
                raise ctypes.WinError(error)
            self.primary = error != 183  # ERROR_ALREADY_EXISTS
            if not self.primary:
                if not k.SetEvent(self.event):
                    raise ctypes.WinError(ctypes.get_last_error())
                lifecycle_log("duplicate launch blocked; activation signaled")
        except BaseException:
            self.close()
            raise

    def activation_pending(self):
        if self.event is None:
            return False
        result = self.kernel.WaitForSingleObject(self.event, 0)
        if result == 0:
            return True
        if result != 258:  # WAIT_TIMEOUT
            raise ctypes.WinError(ctypes.get_last_error())
        return False

    def close(self):
        for attr in ("mutex", "event"):
            handle = getattr(self, attr)
            if handle:
                self.kernel.CloseHandle(handle)
                setattr(self, attr, None)


def configure_audience_window(window):
    """观众窗口是辅助显示，不建立独立任务栏或 Alt+Tab 入口。"""
    if sys.platform == "win32":
        # Tk 在初次显示时使用 WS_EX_TOOLWINDOW；必须在窗口映射之前设置。
        window.attributes("-toolwindow", True)
        lifecycle_log("audience configured as Windows tool window")


def lift_without_activation(window):
    """只调整显示层级，不激活观众窗口、不将其设为永久置顶。"""
    if sys.platform != "win32":
        window.lift()
        return
    user32 = ctypes.windll.user32
    ancestor = user32.GetAncestor
    ancestor.argtypes, ancestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
    move = user32.SetWindowPos
    move.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                     ctypes.c_int, ctypes.c_int, wintypes.UINT]
    move.restype = wintypes.BOOL
    hwnd = ancestor(window.winfo_id(), 2) or window.winfo_id()
    # HWND_TOP, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
    if not move(hwnd, None, 0, 0, 0, 0, 0x0213):
        raise OSError("Unable to raise audience window")


SHORTCUT_FOLDER_LABELS = {'en': 'Custom shortcut file location (click to open):',
 'zh-TW': '自訂快捷鍵檔案儲存位置（點擊下方連結開啟）：',
 'zh-CN': '自定义快捷键文件保存位置（点击下方链接打开）：',
 'yue': '自訂快捷鍵檔案儲存位置（撳下面條連結開啟）：',
 'mn': 'Товчлолын файлын байршил (дарж нээнэ):',
 'ja': 'カスタムショートカットファイルの保存先（クリックして開く）：',
 'ko': '사용자 지정 단축키 파일 저장 위치 (클릭하여 열기):',
 'ms': 'Lokasi fail pintasan tersuai (klik untuk buka):',
 'id': 'Lokasi file pintasan kustom (klik untuk membuka):',
 'fil': 'Lokasyon ng file ng shortcut (i-click upang buksan):',
 'vi': 'Vị trí tệp phím tắt tùy chỉnh (nhấn để mở):',
 'th': 'ตำแหน่งไฟล์ปุ่มลัดที่กำหนดเอง (คลิกเพื่อเปิด):',
 'my': 'စိတ်ကြိုက် ဖြတ်လမ်းခလုတ်ဖိုင် သိမ်းရာနေရာ (ဖွင့်ရန် နှိပ်ပါ):',
 'lo': 'ບ່ອນເກັບໄຟລ໌ປຸ່ມລັດ (ກົດເພື່ອເປີດ):',
 'km': 'ទីតាំងឯកសារគ្រាប់ចុចផ្លូវកាត់ (ចុចដើម្បីបើក)៖',
 'jv': 'Panggonan berkas trabasan (klik kanggo mbukak):',
 'su': 'Lokasi berkas potong kompas (klik pikeun muka):',
 'bn': 'কাস্টম শর্টকাট ফাইলের অবস্থান (খুলতে ক্লিক করুন):',
 'ne': 'आफूले बनाएका सर्टकट फाइलको स्थान (खोल्न क्लिक गर्नुहोस्):',
 'hi': 'कस्टम शॉर्टकट फ़ाइल का स्थान (खोलने के लिए क्लिक करें):',
 'bho': 'शॉर्टकट फाइल के जगह (खोले खातिर क्लिक करीं):',
 'or': 'ନିଜସ୍ୱ ସର୍ଟକଟ୍ ଫାଇଲ୍ ଅବସ୍ଥାନ (ଖୋଲିବାକୁ କ୍ଲିକ୍ କରନ୍ତୁ):',
 'mr': 'सानुकूल शॉर्टकट फाइलचे स्थान (उघडण्यासाठी क्लिक करा):',
 'gu': 'કસ્ટમ શૉર્ટકટ ફાઇલનું સ્થાન (ખોલવા ક્લિક કરો):',
 'pa-Guru': 'ਕਸਟਮ ਸ਼ਾਰਟਕੱਟ ਫਾਈਲ ਦਾ ਟਿਕਾਣਾ (ਖੋਲ੍ਹਣ ਲਈ ਕਲਿੱਕ ਕਰੋ):',
 'pa-Arab': 'شارٹ کٹ فائل دی جگہ (کھولن لئی کلک کرو):',
 'ur': 'حسب ضرورت شارٹ کٹ فائل کا مقام (کھولنے کے لیے کلک کریں):',
 'te': 'అనుకూల షార్ట్\u200cకట్ ఫైల్ స్థానం (తెరవడానికి క్లిక్ చేయండి):',
 'kn': 'ಕಸ್ಟಮ್ ಶಾರ್ಟ್\u200cಕಟ್ ಫೈಲ್ ಸ್ಥಳ (ತೆರೆಯಲು ಕ್ಲಿಕ್ ಮಾಡಿ):',
 'ml': 'ഇഷ്ടാനുസൃത ഷോർട്ട്\u200cകട്ട് ഫയൽ സ്ഥാനം (തുറക്കാൻ ക്ലിക്ക് ചെയ്യുക):',
 'ta': 'தனிப்பயன் குறுக்குவழிக் கோப்பு இருப்பிடம் (திறக்க கிளிக் செய்யவும்):',
 'si': 'අභිරුචි කෙටිමං ගොනුවේ ස්ථානය (විවෘත කිරීමට ක්ලික් කරන්න):',
 'kk': 'Пернелер тіркесімі файлының орны (ашу үшін басыңыз):',
 'ky': 'Ыкчам баскычтар файлынын орду (ачуу үчүн басыңыз):',
 'uz': 'Maxsus yorliq fayli joylashuvi (ochish uchun bosing):',
 'tg': 'Ҷойи файли миёнбурҳо (барои кушодан пахш кунед):',
 'tk': 'Gysga ýol faýlynyň ýeri (açmak üçin basyň):',
 'ps': 'د لنډلارو فایل ځای (د پرانیستلو لپاره کلیک وکړئ):',
 'prs': 'محل فایل کلیدهای میانبر سفارشی (برای باز کردن کلیک کنید):',
 'fa': 'محل فایل میانبرهای سفارشی (برای باز کردن کلیک کنید):',
 'az': 'Qısayol faylının yeri (açmaq üçün klikləyin):',
 'hy': 'Դյուրանցումների ֆայլի տեղը (բացելու համար սեղմեք)։',
 'ka': 'მალსახმობების ფაილის მდებარეობა (გასახსნელად დააწკაპუნეთ):',
 'ku': 'Cihê pelê kurteriyan (ji bo vekirinê bitikînin):',
 'ckb': 'شوێنی پەڕگەی کورتەڕێکان (بۆ کردنەوە کلیک بکە):',
 'tr': 'Özel kısayol dosyasının konumu (açmak için tıklayın):',
 'ar': 'موقع ملف اختصارات لوحة المفاتيح المخصصة (انقر للفتح):',
 'he': 'מיקום קובץ קיצורי הדרך (לחצו לפתיחה):',
 'ru': 'Расположение файла пользовательских сочетаний клавиш (нажмите, чтобы открыть):',
 'uk': 'Розташування файлу власних клавіатурних скорочень (натисніть, щоб відкрити):',
 'pl': 'Lokalizacja pliku własnych skrótów (kliknij, aby otworzyć):',
 'cs': 'Umístění souboru vlastních zkratek (kliknutím otevřete):',
 'sk': 'Umiestnenie súboru vlastných skratiek (kliknutím otvoríte):',
 'hu': 'Az egyéni billentyűparancsok fájljának helye (kattintson a megnyitáshoz):',
 'ro': 'Locația fișierului de comenzi rapide (faceți clic pentru a deschide):',
 'bg': 'Местоположение на файла с клавишни комбинации (натиснете, за да отворите):',
 'lt': 'Sparčiųjų klavišų failo vieta (spustelėkite norėdami atverti):',
 'lv': 'Īsinājumtaustiņu faila atrašanās vieta (noklikšķiniet, lai atvērtu):',
 'et': 'Kohandatud kiirklahvide faili asukoht (avamiseks klõpsake):',
 'fi': 'Mukautettujen pikanäppäinten tiedoston sijainti (avaa napsauttamalla):',
 'sv': 'Plats för anpassad kortkommandofil (klicka för att öppna):',
 'nb': 'Plassering av egendefinert snarveifil (klikk for å åpne):',
 'da': 'Placering af tilpasset genvejsfil (klik for at åbne):',
 'is': 'Staðsetning flýtivísaskrár (smelltu til að opna):',
 'de': 'Speicherort der benutzerdefinierten Tastenkürzeldatei (zum Öffnen klicken):',
 'fr': 'Emplacement du fichier de raccourcis personnalisés (cliquez pour ouvrir) :',
 'nl': 'Locatie van het aangepaste sneltoetsbestand (klik om te openen):',
 'ga': 'Suíomh chomhad na n-aicearraí saincheaptha (cliceáil le hoscailt):',
 'cy': 'Lleoliad y ffeil llwybrau byr (cliciwch i agor):',
 'gd': 'Àite faidhle nan ath-ghoiridean gnàthaichte (briog gus fosgladh):',
 'br': "Lec'h restr ar berradennoù (klikit evit digeriñ):",
 'kw': 'Tyller restren an berrheansow (klyckya rag ygeri):',
 'gv': 'Ynnyd coadan ny giareyderyn (click dy osley):',
 'sl': 'Mesto datoteke bližnjic po meri (kliknite za odpiranje):',
 'hr': 'Mjesto datoteke prilagođenih prečaca (kliknite za otvaranje):',
 'sr': 'Локација датотеке пречица (кликните за отварање):',
 'mk': 'Локација на датотеката со кратенки (кликнете за отворање):',
 'sq': 'Vendndodhja e skedarit të shkurtoreve (klikoni për të hapur):',
 'el': 'Θέση αρχείου προσαρμοσμένων συντομεύσεων (κάντε κλικ για άνοιγμα):',
 'it': 'Posizione del file delle scorciatoie personalizzate (fai clic per aprire):',
 'ca': 'Ubicació del fitxer de dreceres personalitzades (feu clic per obrir):',
 'es': 'Ubicación del archivo de atajos personalizados (haz clic para abrir):',
 'pt': 'Localização do ficheiro de atalhos personalizados (clique para abrir):',
 'so': 'Goobta faylka furayaasha gaaban (guji si aad u furto):',
 'am': 'የብጁ አቋራጭ ቁልፎች ፋይል ቦታ (ለመክፈት ጠቅ ያድርጉ):',
 'om': 'Bakka faayila furtuu gabaabaa (banuuf cuqaasi):',
 'sw': 'Mahali pa faili la mikato maalum (bofya ili kufungua):',
 'rw': "Aho dosiye y'amahina ibikwa (kanda kugira ngo ufungure):",
 'mg': "Toeran'ny rakitra hitsin-dàlana (tsindrio hanokafana):",
 'ln': 'Esika ya fichier ya banzela mokuse (finá mpo na kofungola):',
 'ha': 'Wurin fayil ɗin gajerun hanyoyi (danna don buɗewa):',
 'ff': 'Nokku fiilde ɗowirɗe raɓɓe (ɗoɓɓu ngam udditde):',
 'yo': 'Ibi fáìlì ọ̀nà abuja (tẹ láti ṣí):',
 'ig': 'Ebe faịlụ ụzọ mkpirisi dị (pịa iji mepee):',
 'sn': 'Nzvimbo yefaira rezvidimburiso (tinya kuti uvhure):',
 'zu': 'Indawo yefayela lezinqamuleli (chofoza ukuze uvule):',
 'af': 'Ligging van pasgemaakte kortpadsleutellêer (klik om oop te maak):',
 'pt-BR': 'Local do arquivo de atalhos personalizados (clique para abrir):',
 'qu': "Utqay ñan khipu maypi kasqan (kichanapaq ñit'iy):",
 'ay': "Jisk'a thakhi archivon utjki (jist'arañatak likt'am):",
 'gn': "Mbohape mbyky marandurenda renda (eikutu eipe'a hag̃ua):",
 'yua': "Tu'ux yaan le archivo ti' teclas rápidas (píik' utia'al a je'ik):",
 'ht': 'Kote fichye rakousi pèsonalize a ye (klike pou ouvri):',
 'tpi': 'Ples bilong fail bilong sotkat (klik bilong opim):',
 'pis': 'Ples bilong sotkat fael (klik for openem):',
 'bi': 'Ples blong sotkat fael (klik blong openem):',
 'fj': 'Vanua e maroroi kina na faile ni sala lekaleka (tabaka me dolava):',
 'gil': 'Te tabo n te beeba n shortcut (taetae n kauka):',
 'mi': 'Te wāhi o te kōnae pokatata ritenga (pāwhiritia hei whakatuwhera):',
 'to': 'Feituʻu ʻo e faile halatuʻusi (lomi ke fakaava):',
 'sm': "Nofoaga o le faila o auala 'alo (kiliki e tatala):",
 'ty': 'Vahi no te putu parau o te mau taviri poto (pata no te iriti):',
 'haw': 'Kahi o ka waihona pōkole hoʻopilikino ʻia (kaomi e wehe):',
 'eo': 'Loko de la dosiero de propraj klavkombinoj (alklaku por malfermi):'}

# 快捷键配置独立于语言包，JSON 中只储存经过验证的按键名称。
SHORTCUT_UI = {'ms': {'Reset both scores to zero?': 'Tetapkan kedua-dua skor kepada sifar?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Klik kekunci untuk menukar. Esc '
                                                                                       'membatalkan; Delete mengosongkan '
                                                                                       'pintasan.',
        'Function': 'Fungsi',
        'Default': 'Lalai',
        'Custom': 'Tersuai',
        'Invalid configuration. Defaults loaded.': 'Konfigurasi tidak sah. Lalai dimuatkan.',
        'Press a key…': 'Tekan kekunci…',
        'Reserved key or combination. Use a single supported key.': 'Kekunci atau gabungan terpelihara. Gunakan satu kekunci '
                                                                    'yang disokong.',
        'Key already assigned: ': 'Kekunci sudah digunakan: ',
        'Select a shortcut first.': 'Pilih pintasan dahulu.',
        'Clear selected shortcut': 'Kosongkan pintasan terpilih',
        'Could not save: ': 'Gagal menyimpan: ',
        'Restore Defaults': 'Pulihkan Lalai',
        'Save & Apply': 'Simpan & Gunakan'},
 'id': {'Reset both scores to zero?': 'Atur kedua skor ke nol?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Klik tombol untuk mengubah. Esc '
                                                                                       'membatalkan; Delete menghapus pintasan.',
        'Function': 'Fungsi',
        'Default': 'Bawaan',
        'Custom': 'Kustom',
        'Invalid configuration. Defaults loaded.': 'Konfigurasi tidak valid. Bawaan dimuat.',
        'Press a key…': 'Tekan tombol…',
        'Reserved key or combination. Use a single supported key.': 'Tombol atau kombinasi terlarang. Gunakan satu tombol yang '
                                                                    'didukung.',
        'Key already assigned: ': 'Tombol sudah digunakan: ',
        'Select a shortcut first.': 'Pilih pintasan dahulu.',
        'Clear selected shortcut': 'Hapus pintasan terpilih',
        'Could not save: ': 'Gagal menyimpan: ',
        'Restore Defaults': 'Pulihkan Bawaan',
        'Save & Apply': 'Simpan & Terapkan'},
 'ja': {'Reset both scores to zero?': '両方の得点をゼロにしますか？',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'キーをクリックして変更します。Escで取消、Deleteで解除します。',
        'Function': '機能',
        'Default': '既定',
        'Custom': 'カスタム',
        'Invalid configuration. Defaults loaded.': '設定が無効です。既定値を読み込みました。',
        'Press a key…': 'キーを押してください…',
        'Reserved key or combination. Use a single supported key.': '予約済みのキーまたは組み合わせです。対応する単一キーを使用してください。',
        'Key already assigned: ': '既に割り当て済み：',
        'Select a shortcut first.': '先にショートカットを選択してください。',
        'Clear selected shortcut': '選択したキーを解除',
        'Could not save: ': '保存できません：',
        'Restore Defaults': '既定値に戻す',
        'Save & Apply': '保存して適用'},
 'ko': {'Reset both scores to zero?': '양쪽 점수를 0으로 초기화할까요?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': '키를 클릭하여 변경하세요. Esc는 취소, Delete는 선택한 단축키를 '
                                                                                       '해제합니다.',
        'Function': '기능',
        'Default': '기본값',
        'Custom': '사용자 지정',
        'Invalid configuration. Defaults loaded.': '잘못된 설정입니다. 기본값을 불러왔습니다.',
        'Press a key…': '키를 누르세요…',
        'Reserved key or combination. Use a single supported key.': '예약된 키 또는 조합입니다. 지원되는 단일 키를 사용하세요.',
        'Key already assigned: ': '이미 지정된 키: ',
        'Select a shortcut first.': '먼저 단축키를 선택하세요.',
        'Clear selected shortcut': '선택한 단축키 해제',
        'Could not save: ': '저장할 수 없음: ',
        'Restore Defaults': '기본값 복원',
        'Save & Apply': '저장 및 적용'},
 'de': {'Reset both scores to zero?': 'Beide Punktestände auf null setzen?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Klicken Sie auf eine Taste zum Ändern. '
                                                                                       'Esc bricht ab; Entf löscht die Belegung.',
        'Function': 'Funktion',
        'Default': 'Standard',
        'Custom': 'Benutzerdefiniert',
        'Invalid configuration. Defaults loaded.': 'Ungültige Konfiguration. Standardwerte geladen.',
        'Press a key…': 'Taste drücken…',
        'Reserved key or combination. Use a single supported key.': 'Reservierte Taste oder Kombination. Verwenden Sie eine '
                                                                    'unterstützte Einzeltaste.',
        'Key already assigned: ': 'Taste bereits belegt: ',
        'Select a shortcut first.': 'Wählen Sie zuerst ein Kürzel.',
        'Clear selected shortcut': 'Ausgewähltes Kürzel löschen',
        'Could not save: ': 'Speichern fehlgeschlagen: ',
        'Restore Defaults': 'Standard wiederherstellen',
        'Save & Apply': 'Speichern und anwenden'},
 'fr': {'Reset both scores to zero?': 'Remettre les deux scores à zéro ?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Cliquez sur une touche pour la modifier. '
                                                                                       'Échap annule ; Suppr efface le '
                                                                                       'raccourci.',
        'Function': 'Fonction',
        'Default': 'Par défaut',
        'Custom': 'Personnalisé',
        'Invalid configuration. Defaults loaded.': 'Configuration invalide. Valeurs par défaut chargées.',
        'Press a key…': 'Appuyez sur une touche…',
        'Reserved key or combination. Use a single supported key.': 'Touche ou combinaison réservée. Utilisez une seule touche '
                                                                    'compatible.',
        'Key already assigned: ': 'Touche déjà attribuée : ',
        'Select a shortcut first.': 'Sélectionnez d’abord un raccourci.',
        'Clear selected shortcut': 'Effacer le raccourci sélectionné',
        'Could not save: ': 'Impossible d’enregistrer : ',
        'Restore Defaults': 'Rétablir les valeurs par défaut',
        'Save & Apply': 'Enregistrer et appliquer'},
 'es': {'Reset both scores to zero?': '¿Restablecer ambos marcadores a cero?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Haz clic en una tecla para cambiarla. '
                                                                                       'Esc cancela; Supr borra el atajo.',
        'Function': 'Función',
        'Default': 'Predeterminado',
        'Custom': 'Personalizado',
        'Invalid configuration. Defaults loaded.': 'Configuración no válida. Se cargaron los valores predeterminados.',
        'Press a key…': 'Pulsa una tecla…',
        'Reserved key or combination. Use a single supported key.': 'Tecla o combinación reservada. Usa una sola tecla '
                                                                    'compatible.',
        'Key already assigned: ': 'Tecla ya asignada: ',
        'Select a shortcut first.': 'Selecciona primero un atajo.',
        'Clear selected shortcut': 'Borrar atajo seleccionado',
        'Could not save: ': 'No se pudo guardar: ',
        'Restore Defaults': 'Restaurar valores predeterminados',
        'Save & Apply': 'Guardar y aplicar'},
 'pt': {'Reset both scores to zero?': 'Repor ambas as pontuações a zero?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Clique numa tecla para a alterar. Esc '
                                                                                       'cancela; Delete limpa o atalho.',
        'Function': 'Função',
        'Default': 'Predefinição',
        'Custom': 'Personalizado',
        'Invalid configuration. Defaults loaded.': 'Configuração inválida. Predefinições carregadas.',
        'Press a key…': 'Prima uma tecla…',
        'Reserved key or combination. Use a single supported key.': 'Tecla ou combinação reservada. Utilize uma tecla suportada.',
        'Key already assigned: ': 'Tecla já atribuída: ',
        'Select a shortcut first.': 'Selecione primeiro um atalho.',
        'Clear selected shortcut': 'Limpar atalho selecionado',
        'Could not save: ': 'Não foi possível guardar: ',
        'Restore Defaults': 'Restaurar predefinições',
        'Save & Apply': 'Guardar e aplicar'},
 'pt-BR': {'Reset both scores to zero?': 'Zerar as duas pontuações?',
           'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Clique em uma tecla para alterá-la. '
                                                                                          'Esc cancela; Delete limpa o atalho.',
           'Function': 'Função',
           'Default': 'Padrão',
           'Custom': 'Personalizado',
           'Invalid configuration. Defaults loaded.': 'Configuração inválida. Padrões carregados.',
           'Press a key…': 'Pressione uma tecla…',
           'Reserved key or combination. Use a single supported key.': 'Tecla ou combinação reservada. Use uma única tecla '
                                                                       'compatível.',
           'Key already assigned: ': 'Tecla já atribuída: ',
           'Select a shortcut first.': 'Selecione um atalho primeiro.',
           'Clear selected shortcut': 'Limpar atalho selecionado',
           'Could not save: ': 'Não foi possível salvar: ',
           'Restore Defaults': 'Restaurar padrões',
           'Save & Apply': 'Salvar e aplicar'},
 'it': {'Reset both scores to zero?': 'Azzerare entrambi i punteggi?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Fai clic su un tasto per cambiarlo. Esc '
                                                                                       'annulla; Canc rimuove la scorciatoia.',
        'Function': 'Funzione',
        'Default': 'Predefinito',
        'Custom': 'Personalizzato',
        'Invalid configuration. Defaults loaded.': 'Configurazione non valida. Caricati i valori predefiniti.',
        'Press a key…': 'Premi un tasto…',
        'Reserved key or combination. Use a single supported key.': 'Tasto o combinazione riservata. Usa un singolo tasto '
                                                                    'supportato.',
        'Key already assigned: ': 'Tasto già assegnato: ',
        'Select a shortcut first.': 'Seleziona prima una scorciatoia.',
        'Clear selected shortcut': 'Cancella scorciatoia selezionata',
        'Could not save: ': 'Impossibile salvare: ',
        'Restore Defaults': 'Ripristina predefiniti',
        'Save & Apply': 'Salva e applica'},
 'nl': {'Reset both scores to zero?': 'Beide scores op nul zetten?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Klik op een toets om te wijzigen. Esc '
                                                                                       'annuleert; Delete wist de sneltoets.',
        'Function': 'Functie',
        'Default': 'Standaard',
        'Custom': 'Aangepast',
        'Invalid configuration. Defaults loaded.': 'Ongeldige configuratie. Standaardwaarden geladen.',
        'Press a key…': 'Druk op een toets…',
        'Reserved key or combination. Use a single supported key.': 'Gereserveerde toets of combinatie. Gebruik één ondersteunde '
                                                                    'toets.',
        'Key already assigned: ': 'Toets al toegewezen: ',
        'Select a shortcut first.': 'Selecteer eerst een sneltoets.',
        'Clear selected shortcut': 'Geselecteerde sneltoets wissen',
        'Could not save: ': 'Kan niet opslaan: ',
        'Restore Defaults': 'Standaardwaarden herstellen',
        'Save & Apply': 'Opslaan en toepassen'},
 'ru': {'Reset both scores to zero?': 'Сбросить оба счёта до нуля?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Нажмите на клавишу для изменения. Esc '
                                                                                       'отменяет; Delete удаляет назначение.',
        'Function': 'Функция',
        'Default': 'По умолчанию',
        'Custom': 'Пользовательская',
        'Invalid configuration. Defaults loaded.': 'Неверная конфигурация. Загружены настройки по умолчанию.',
        'Press a key…': 'Нажмите клавишу…',
        'Reserved key or combination. Use a single supported key.': 'Зарезервированная клавиша или сочетание. Используйте одну '
                                                                    'поддерживаемую клавишу.',
        'Key already assigned: ': 'Клавиша уже назначена: ',
        'Select a shortcut first.': 'Сначала выберите сочетание.',
        'Clear selected shortcut': 'Удалить выбранное назначение',
        'Could not save: ': 'Не удалось сохранить: ',
        'Restore Defaults': 'Восстановить настройки',
        'Save & Apply': 'Сохранить и применить'},
 'uk': {'Reset both scores to zero?': 'Скинути обидва рахунки до нуля?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Натисніть клавішу, щоб змінити її. Esc '
                                                                                       'скасовує; Delete очищує призначення.',
        'Function': 'Функція',
        'Default': 'Типово',
        'Custom': 'Власна',
        'Invalid configuration. Defaults loaded.': 'Неправильна конфігурація. Завантажено типові налаштування.',
        'Press a key…': 'Натисніть клавішу…',
        'Reserved key or combination. Use a single supported key.': 'Зарезервована клавіша або комбінація. Використайте одну '
                                                                    'підтримувану клавішу.',
        'Key already assigned: ': 'Клавішу вже призначено: ',
        'Select a shortcut first.': 'Спочатку виберіть скорочення.',
        'Clear selected shortcut': 'Очистити вибране скорочення',
        'Could not save: ': 'Не вдалося зберегти: ',
        'Restore Defaults': 'Відновити типові',
        'Save & Apply': 'Зберегти й застосувати'},
 'ar': {'Reset both scores to zero?': 'هل تريد تصفير نتيجتي الفريقين؟',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'انقر على مفتاح لتغييره. Esc للإلغاء '
                                                                                       'وDelete لمسح الاختصار.',
        'Function': 'الوظيفة',
        'Default': 'الافتراضي',
        'Custom': 'مخصص',
        'Invalid configuration. Defaults loaded.': 'إعداد غير صالح. تم تحميل الإعدادات الافتراضية.',
        'Press a key…': 'اضغط على مفتاح…',
        'Reserved key or combination. Use a single supported key.': 'مفتاح أو مجموعة محجوزة. استخدم مفتاحًا واحدًا مدعومًا.',
        'Key already assigned: ': 'المفتاح مستخدم بالفعل: ',
        'Select a shortcut first.': 'اختر اختصارًا أولًا.',
        'Clear selected shortcut': 'مسح الاختصار المحدد',
        'Could not save: ': 'تعذر الحفظ: ',
        'Restore Defaults': 'استعادة الافتراضيات',
        'Save & Apply': 'حفظ وتطبيق'},
 'hi': {'Reset both scores to zero?': 'दोनों स्कोर शून्य करें?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'बदलने के लिए कुंजी पर क्लिक करें। Esc '
                                                                                       'रद्द करता है; Delete शॉर्टकट हटाता है।',
        'Function': 'कार्य',
        'Default': 'डिफ़ॉल्ट',
        'Custom': 'कस्टम',
        'Invalid configuration. Defaults loaded.': 'अमान्य कॉन्फ़िगरेशन। डिफ़ॉल्ट लोड किए गए।',
        'Press a key…': 'कुंजी दबाएँ…',
        'Reserved key or combination. Use a single supported key.': 'आरक्षित कुंजी या संयोजन। एक समर्थित कुंजी उपयोग करें।',
        'Key already assigned: ': 'कुंजी पहले से आवंटित है: ',
        'Select a shortcut first.': 'पहले शॉर्टकट चुनें।',
        'Clear selected shortcut': 'चयनित शॉर्टकट हटाएँ',
        'Could not save: ': 'सहेज नहीं सके: ',
        'Restore Defaults': 'डिफ़ॉल्ट पुनर्स्थापित करें',
        'Save & Apply': 'सहेजें और लागू करें'},
 'bn': {'Reset both scores to zero?': 'উভয় স্কোর শূন্য করবেন?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'বদলাতে কী-তে ক্লিক করুন। Esc বাতিল করে; '
                                                                                       'Delete শর্টকাট মুছে দেয়।',
        'Function': 'কাজ',
        'Default': 'ডিফল্ট',
        'Custom': 'কাস্টম',
        'Invalid configuration. Defaults loaded.': 'অবৈধ কনফিগারেশন। ডিফল্ট লোড হয়েছে।',
        'Press a key…': 'কী চাপুন…',
        'Reserved key or combination. Use a single supported key.': 'সংরক্ষিত কী বা সমন্বয়। একটি সমর্থিত কী ব্যবহার করুন।',
        'Key already assigned: ': 'কী ইতিমধ্যে বরাদ্দ: ',
        'Select a shortcut first.': 'প্রথমে শর্টকাট নির্বাচন করুন।',
        'Clear selected shortcut': 'নির্বাচিত শর্টকাট মুছুন',
        'Could not save: ': 'সংরক্ষণ করা যায়নি: ',
        'Restore Defaults': 'ডিফল্ট পুনরুদ্ধার',
        'Save & Apply': 'সংরক্ষণ ও প্রয়োগ'},
 'th': {'Reset both scores to zero?': 'ตั้งคะแนนทั้งสองฝ่ายเป็นศูนย์หรือไม่?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'คลิกปุ่มเพื่อเปลี่ยน Esc ยกเลิก และ '
                                                                                       'Delete ล้างปุ่มลัด',
        'Function': 'ฟังก์ชัน',
        'Default': 'ค่าเริ่มต้น',
        'Custom': 'กำหนดเอง',
        'Invalid configuration. Defaults loaded.': 'การตั้งค่าไม่ถูกต้อง โหลดค่าเริ่มต้นแล้ว',
        'Press a key…': 'กดปุ่ม…',
        'Reserved key or combination. Use a single supported key.': 'ปุ่มหรือชุดปุ่มที่สงวนไว้ ใช้ปุ่มเดียวที่รองรับ',
        'Key already assigned: ': 'ปุ่มนี้ถูกกำหนดแล้ว: ',
        'Select a shortcut first.': 'เลือกปุ่มลัดก่อน',
        'Clear selected shortcut': 'ล้างปุ่มลัดที่เลือก',
        'Could not save: ': 'บันทึกไม่ได้: ',
        'Restore Defaults': 'คืนค่าเริ่มต้น',
        'Save & Apply': 'บันทึกและใช้'},
 'vi': {'Reset both scores to zero?': 'Đặt lại cả hai điểm số về 0?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Nhấn vào phím để thay đổi. Esc hủy; '
                                                                                       'Delete xóa phím tắt.',
        'Function': 'Chức năng',
        'Default': 'Mặc định',
        'Custom': 'Tùy chỉnh',
        'Invalid configuration. Defaults loaded.': 'Cấu hình không hợp lệ. Đã tải mặc định.',
        'Press a key…': 'Nhấn một phím…',
        'Reserved key or combination. Use a single supported key.': 'Phím hoặc tổ hợp dành riêng. Dùng một phím được hỗ trợ.',
        'Key already assigned: ': 'Phím đã được gán: ',
        'Select a shortcut first.': 'Chọn phím tắt trước.',
        'Clear selected shortcut': 'Xóa phím tắt đã chọn',
        'Could not save: ': 'Không thể lưu: ',
        'Restore Defaults': 'Khôi phục mặc định',
        'Save & Apply': 'Lưu và áp dụng'},
 'fil': {'Reset both scores to zero?': 'Ibalik sa zero ang dalawang puntos?',
         'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'I-click ang key upang baguhin. Esc para '
                                                                                        'kanselahin; Delete para alisin.',
         'Function': 'Gamit',
         'Default': 'Default',
         'Custom': 'Pasadya',
         'Invalid configuration. Defaults loaded.': 'Di-wastong configuration. Na-load ang default.',
         'Press a key…': 'Pindutin ang key…',
         'Reserved key or combination. Use a single supported key.': 'Nakareserbang key o kombinasyon. Gumamit ng isang '
                                                                     'suportadong key.',
         'Key already assigned: ': 'Nagamit na ang key: ',
         'Select a shortcut first.': 'Pumili muna ng shortcut.',
         'Clear selected shortcut': 'Alisin ang napiling shortcut',
         'Could not save: ': 'Hindi ma-save: ',
         'Restore Defaults': 'Ibalik ang default',
         'Save & Apply': 'I-save at ilapat'},
 'tr': {'Reset both scores to zero?': 'Her iki skoru sıfırlamak istiyor musunuz?',
        'Click a key to change it. Esc cancels; Delete clears the selected shortcut.': 'Değiştirmek için tuşa tıklayın. Esc '
                                                                                       'iptal eder; Delete kısayolu temizler.',
        'Function': 'İşlev',
        'Default': 'Varsayılan',
        'Custom': 'Özel',
        'Invalid configuration. Defaults loaded.': 'Geçersiz yapılandırma. Varsayılanlar yüklendi.',
        'Press a key…': 'Bir tuşa basın…',
        'Reserved key or combination. Use a single supported key.': 'Ayrılmış tuş veya birleşim. Desteklenen tek bir tuş '
                                                                    'kullanın.',
        'Key already assigned: ': 'Tuş zaten atanmış: ',
        'Select a shortcut first.': 'Önce bir kısayol seçin.',
        'Clear selected shortcut': 'Seçili kısayolu temizle',
        'Could not save: ': 'Kaydedilemedi: ',
        'Restore Defaults': 'Varsayılanları geri yükle',
        'Save & Apply': 'Kaydet ve uygula'}}

for _code, _feedback in {'ms': {'Capture cancelled.': 'Penangkapan dibatalkan.',
        'Selected: ': 'Dipilih: ',
        'Defaults restored. Save & Apply to confirm.': 'Pintasan lalai dipulihkan. Simpan & Gunakan untuk mengesahkan.',
        'Shortcut cleared: ': 'Pintasan dikosongkan: '},
 'id': {'Capture cancelled.': 'Perekaman tombol dibatalkan.',
        'Selected: ': 'Dipilih: ',
        'Defaults restored. Save & Apply to confirm.': 'Pintasan bawaan dipulihkan. Simpan & Terapkan untuk '
                                                       'mengonfirmasi.',
        'Shortcut cleared: ': 'Pintasan dihapus: '},
 'ja': {'Capture cancelled.': 'キー入力を取り消しました。',
        'Selected: ': '選択中：',
        'Defaults restored. Save & Apply to confirm.': '既定値に戻しました。保存して適用してください。',
        'Shortcut cleared: ': '解除したショートカット：'},
 'ko': {'Capture cancelled.': '키 입력이 취소되었습니다.',
        'Selected: ': '선택됨: ',
        'Defaults restored. Save & Apply to confirm.': '기본값을 복원했습니다. 저장 및 적용을 눌러 확인하세요.',
        'Shortcut cleared: ': '해제된 단축키: '},
 'de': {'Capture cancelled.': 'Tastenerfassung abgebrochen.',
        'Selected: ': 'Ausgewählt: ',
        'Defaults restored. Save & Apply to confirm.': 'Standardwerte wiederhergestellt. Speichern und anwenden zum '
                                                       'Bestätigen.',
        'Shortcut cleared: ': 'Kürzel gelöscht: '},
 'fr': {'Capture cancelled.': 'Capture annulée.',
        'Selected: ': 'Sélectionné : ',
        'Defaults restored. Save & Apply to confirm.': 'Valeurs par défaut rétablies. Enregistrez et appliquez pour '
                                                       'confirmer.',
        'Shortcut cleared: ': 'Raccourci effacé : '},
 'es': {'Capture cancelled.': 'Captura cancelada.',
        'Selected: ': 'Seleccionado: ',
        'Defaults restored. Save & Apply to confirm.': 'Valores predeterminados restaurados. Guarda y aplica para '
                                                       'confirmar.',
        'Shortcut cleared: ': 'Atajo borrado: '},
 'pt': {'Capture cancelled.': 'Captura cancelada.',
        'Selected: ': 'Selecionado: ',
        'Defaults restored. Save & Apply to confirm.': 'Predefinições restauradas. Guarde e aplique para confirmar.',
        'Shortcut cleared: ': 'Atalho limpo: '},
 'pt-BR': {'Capture cancelled.': 'Captura cancelada.',
           'Selected: ': 'Selecionado: ',
           'Defaults restored. Save & Apply to confirm.': 'Padrões restaurados. Salve e aplique para confirmar.',
           'Shortcut cleared: ': 'Atalho removido: '},
 'it': {'Capture cancelled.': 'Acquisizione annullata.',
        'Selected: ': 'Selezionato: ',
        'Defaults restored. Save & Apply to confirm.': 'Predefiniti ripristinati. Salva e applica per confermare.',
        'Shortcut cleared: ': 'Scorciatoia rimossa: '},
 'nl': {'Capture cancelled.': 'Toetsinvoer geannuleerd.',
        'Selected: ': 'Geselecteerd: ',
        'Defaults restored. Save & Apply to confirm.': 'Standaardwaarden hersteld. Sla op en pas toe om te bevestigen.',
        'Shortcut cleared: ': 'Sneltoets gewist: '},
 'ru': {'Capture cancelled.': 'Ввод отменён.',
        'Selected: ': 'Выбрано: ',
        'Defaults restored. Save & Apply to confirm.': 'Настройки по умолчанию восстановлены. Сохраните и примените.',
        'Shortcut cleared: ': 'Назначение удалено: '},
 'uk': {'Capture cancelled.': 'Введення скасовано.',
        'Selected: ': 'Вибрано: ',
        'Defaults restored. Save & Apply to confirm.': 'Типові налаштування відновлено. Збережіть і застосуйте.',
        'Shortcut cleared: ': 'Скорочення очищено: '},
 'ar': {'Capture cancelled.': 'تم إلغاء التقاط المفتاح.',
        'Selected: ': 'المحدد: ',
        'Defaults restored. Save & Apply to confirm.': 'تمت استعادة الإعدادات الافتراضية. احفظ وطبّق للتأكيد.',
        'Shortcut cleared: ': 'تم مسح الاختصار: '},
 'hi': {'Capture cancelled.': 'कुंजी कैप्चर रद्द किया गया।',
        'Selected: ': 'चयनित: ',
        'Defaults restored. Save & Apply to confirm.': 'डिफ़ॉल्ट पुनर्स्थापित। पुष्टि के लिए सहेजें और लागू करें।',
        'Shortcut cleared: ': 'शॉर्टकट हटाया गया: '},
 'bn': {'Capture cancelled.': 'কী গ্রহণ বাতিল হয়েছে।',
        'Selected: ': 'নির্বাচিত: ',
        'Defaults restored. Save & Apply to confirm.': 'ডিফল্ট পুনরুদ্ধার হয়েছে। নিশ্চিত করতে সংরক্ষণ ও প্রয়োগ করুন।',
        'Shortcut cleared: ': 'শর্টকাট মুছে দেওয়া হয়েছে: '},
 'th': {'Capture cancelled.': 'ยกเลิกการรับปุ่มแล้ว',
        'Selected: ': 'เลือกแล้ว: ',
        'Defaults restored. Save & Apply to confirm.': 'คืนค่าเริ่มต้นแล้ว บันทึกและใช้เพื่อยืนยัน',
        'Shortcut cleared: ': 'ล้างปุ่มลัดแล้ว: '},
 'vi': {'Capture cancelled.': 'Đã hủy ghi nhận phím.',
        'Selected: ': 'Đã chọn: ',
        'Defaults restored. Save & Apply to confirm.': 'Đã khôi phục mặc định. Lưu và áp dụng để xác nhận.',
        'Shortcut cleared: ': 'Đã xóa phím tắt: '},
 'fil': {'Capture cancelled.': 'Kinansela ang pagkuha ng key.',
         'Selected: ': 'Napili: ',
         'Defaults restored. Save & Apply to confirm.': 'Naibalik ang default. I-save at ilapat upang kumpirmahin.',
         'Shortcut cleared: ': 'Naalis ang shortcut: '},
 'tr': {'Capture cancelled.': 'Tuş yakalama iptal edildi.',
        'Selected: ': 'Seçili: ',
        'Defaults restored. Save & Apply to confirm.': 'Varsayılanlar geri yüklendi. Onaylamak için kaydedin ve '
                                                       'uygulayın.',
        'Shortcut cleared: ': 'Kısayol temizlendi: '}}.items():
    SHORTCUT_UI[_code].update(_feedback)

SHORTCUTS_DISPLAY = r"%LOCALAPPDATA%\Whisker\PhotoScoreboard\Shortcuts"
SHORTCUTS_FILE = "Shortcuts.json"
SHORTCUT_KEYS = {
    "left_plus": "z", "left_minus": "x", "right_plus": "m", "right_minus": "n",
    "swap": "f", "reset": "t", "timer_toggle": "space", "reset_clock": None,
    "edit_names": None, "record": None, "settings": None,
    "fullscreen": "f11", "exit_fullscreen": "escape",
}
LOCKED_SHORTCUTS = {"fullscreen": "f11", "exit_fullscreen": "escape"}
SAFE_SHORTCUT = re.compile(r"(?:[a-z0-9]|f(?:[1-9]|10|12)|space|kp_[0-9]|kp_(?:add|subtract|multiply|divide|decimal))\Z")


def shortcuts_directory():
    return language_pack_directory().parent / "Shortcuts"


def shortcut_name(key):
    if key is None:
        return "—"
    if key.startswith("kp_"):
        return "Num " + {"add": "+", "subtract": "−", "multiply": "×", "divide": "÷", "decimal": "."}.get(key[3:], key[3:])
    return {"space": "Space", "escape": "Esc"}.get(key, key.upper())


def validate_shortcuts(mapping):
    if not isinstance(mapping, dict) or set(mapping) != set(SHORTCUT_KEYS):
        raise ValueError("Invalid shortcut fields.")
    result = {}
    seen = set()
    for action, key in mapping.items():
        if action in LOCKED_SHORTCUTS:
            if key != LOCKED_SHORTCUTS[action]:
                raise ValueError("Reserved shortcuts cannot be changed.")
        elif key is not None and (not isinstance(key, str) or not SAFE_SHORTCUT.fullmatch(key)):
            raise ValueError("Unsupported or reserved key.")
        if key is not None:
            if key in seen:
                raise ValueError("Duplicate shortcut.")
            seen.add(key)
        result[action] = key
    return result


class ShortcutStore:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory is not None else shortcuts_directory()
        self.path = self.directory / SHORTCUTS_FILE
        self.keys = dict(SHORTCUT_KEYS)
        self.error = False
        self.load()

    def load(self):
        self.keys = dict(SHORTCUT_KEYS)
        self.error = False
        def reject_duplicates(items):
            result = {}
            for k, v in items:
                if k in result:
                    raise ValueError("Duplicate JSON key.")
                result[k] = v
            return result
        try:
            with self.path.open("rb") as f:
                raw = f.read(65537)
            if len(raw) > 65536:
                raise ValueError("Configuration too large.")
            data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=reject_duplicates)
            if not isinstance(data, dict) or data.get("format") != "whisker-shortcuts" or type(data.get("version")) is not int or data["version"] != 1:
                raise ValueError("Invalid shortcut format.")
            self.keys = validate_shortcuts(data.get("shortcuts"))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, RecursionError):
            self.error = True

    def save(self, mapping):
        cleaned = validate_shortcuts(mapping)
        payload = (json.dumps({"format": "whisker-shortcuts", "version": 1,
                               "shortcuts": cleaned}, indent=2) + "\n").encode("utf-8")
        self.directory.mkdir(parents=True, exist_ok=True)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", dir=self.directory, prefix=".shortcuts-", suffix=".tmp", delete=False) as f:
                temp = Path(f.name)
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, self.path)
        finally:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass
        self.keys = cleaned
        self.error = False


def shortcut_event_key(event):
    """忽略组合键及系统保留键；Num Lock 不影响普通按键。"""
    state = getattr(event, "state", 0)
    alt_mask = (0x0010 | 0x20000) if sys.platform == "win32" else 0x0008
    if state & (0x0001 | 0x0004 | alt_mask):
        return None
    if sys.platform == "win32":
        try:
            if any(ctypes.windll.user32.GetKeyState(vk) & 0x8000 for vk in (0x12, 0x5B, 0x5C)):
                return None
        except (AttributeError, OSError):
            pass
    key = str(event.keysym).lower()
    return key if SAFE_SHORTCUT.fullmatch(key) or key in LOCKED_SHORTCUTS.values() else None


class ScoreboardApp:
    def __init__(self, root, standalone=False, instance=None):
        self.root = root
        self._standalone = standalone
        self._closing = False
        self._tick_job = None
        self._startup_job = None
        self._instance = instance
        self._instance_job = None
        self._modal_restore_job = None
        self._native_dialog_depth = 0
        self._activation_requested = False
        self._restoring_modal = False
        root.report_callback_exception = self.report_callback_exception
        self._victory_animation = None
        self._result_overlay = None
        self._result_audience_overlay = None
        self._result_focus = None
        self._result_prior_fullscreen = False
        self._result_prior_geometry = None
        self._result_prior_state = "normal"
        self._result_prior_monitors = None
        self._display_check_at = 0.0
        self._changing_displays = False
        self.model = Scoreboard()
        self.clock = MatchClock()
        self.last_clock_second = -1
        self.fullscreen = False
        self.lang = "en"
        self.language_packs = LanguagePackStore()
        self.shortcut_store = ShortcutStore()
        self._shortcut_pressed = set()
        self._shortcut_capture = None
        self._shortcut_capture_widget = None
        self.names_customized = False
        self.localized_widgets = []
        self.modal = None
        # 队名编辑器是主窗内部的 Frame，不是独立的 Windows 窗口。
        self._inline_editor = None
        self._inline_cancel_action = None
        self._inline_focus = None
        self._inline_focus_job = None
        self._dual_sync_job = None
        self._dual_ready = False
        self._dual_foreground = False
        self._dual_restore_requested = False
        self._dual_hidden_by_root = False
        root.title("Whisker Photo Scoreboard v2.4.1 — " + self.tr("control"))
        root.geometry("1100x740")
        root.minsize(760, 500)
        root.configure(bg="#101820")
        root.update_idletasks()
        self.monitors = get_monitors(root)
        self.primary = self.monitors[0]
        self.secondary = (
            self.monitors[SECONDARY_MONITOR_INDEX]
            if 0 < SECONDARY_MONITOR_INDEX < len(self.monitors) else None
        )
        self.set_default_city_names(self.lang)
        self.audience_window = None
        self.audience_board = None
        if self.secondary is not None:
            self._create_audience_window()
        root.protocol("WM_DELETE_WINDOW", self.close_app)
        # 使用 Windows 常见字体；没有时由 Tk 自动选择替代字体。
        self.family = "Microsoft YaHei"
        self.score_family = "Arial"
        self.board = tk.Canvas(root, bg="#101820", highlightthickness=0)
        self.board.pack(side="top", fill="both", expand=True, padx=8, pady=(8, 0))
        self.board.bind("<Configure>", self.redraw)
        self.board.bind("<Double-Button-1>", self.on_double_click)
        self.board.bind("<Button-1>", lambda event: self.board.focus_set())

        control = ttk.Frame(root, padding=(8, 8))
        control.pack(fill="x", side="bottom")
        buttons = [
            ("left_plus", lambda: self.change("left", 1)),
            ("left_minus", lambda: self.change("left", -1)),
            ("swap", self.swap),
            ("reset", self.request_score_reset),
            ("edit_names", self.edit_names),
            ("fullscreen", self.toggle_fullscreen),
            ("right_minus", lambda: self.change("right", -1)),
            ("right_plus", lambda: self.change("right", 1)),
        ]
        for col, (key, command) in enumerate(buttons):
            self.make_button(control, key, command, 0, col)
            control.columnconfigure(col, weight=1, uniform="score_controls")
        extra = ttk.Frame(control)
        extra.grid(row=1, column=0, columnspan=8, sticky="ew", pady=(5, 0))
        self.timer_button = self.make_button(extra, "start", self.toggle_clock, 0, 0)
        for col, (key, command) in enumerate([
            ("reset_clock", self.reset_clock), ("record", self.finish_game),
            ("settings", self.edit_match)
        ], 1):
            self.make_button(extra, key, command, 0, col)
        for col in range(4):
            extra.columnconfigure(col, weight=1, uniform="extra_controls")
        self.shortcut_label = ttk.Label(control, anchor="center", justify="center")
        self.shortcut_label.grid(row=2, column=0, columnspan=8, sticky="ew", pady=(6, 0))
        control.bind("<Configure>", lambda e: self.shortcut_label.configure(wraplength=max(100, e.width-20)))
        bottom = ttk.Frame(control)
        bottom.grid(row=3, column=0, columnspan=8, sticky="e", pady=(5, 0))
        self.make_button(bottom, "instructions", self.show_help, 0, 0, compact=True)
        # 语言选择不再使用系统下拉菜单，统一进入主窗口内嵌模态面板。
        self.lang_button = ttk.Button(bottom, command=self.show_language)
        self.lang_button.grid(row=0, column=1, padx=2, sticky="ew")
        self.shortcut_button = ttk.Button(bottom, text=self._shortcut_title(), command=self.show_shortcuts)
        self.shortcut_button.grid(row=0, column=2, padx=2, sticky="ew")
        self.make_button(bottom, "about", self.show_about, 0, 3, compact=True)
        self.refresh_language()
        root.bind("<KeyPress>", self.on_key)
        root.bind("<KeyRelease>", self._shortcut_release, add="+")
        root.bind("<FocusOut>", self._shortcut_focus_out, add="+")
        root.bind_class("WhiskerScoreboardShortcut", "<KeyPress>", self.on_key)
        root.bind_class("WhiskerScoreboardShortcut", "<KeyRelease>", self._shortcut_release)
        self._install_shortcut_bindtags(root)
        root.bind("<Map>", self._on_root_activation, add="+")
        root.bind("<Map>", self._log_editor_visibility, add="+")
        root.bind("<Unmap>", self._log_editor_visibility, add="+")
        root.bind("<FocusIn>", self._on_root_activation, add="+")
        root.bind("<ButtonPress-1>", self._on_root_activation, add="+")
        # 即使启动时只有一个逻辑显示器，也预先绑定双屏恢复事件。
        if sys.platform == "win32":
            root.bind("<Map>", self._on_dual_root_visibility, add="+")
            root.bind("<Unmap>", self._on_dual_root_visibility, add="+")
            root.bind("<FocusIn>", self._on_dual_root_focus, add="+")
        if instance is not None and instance.event is not None:
            self._instance_job = root.after(250, self._poll_instance)

        root.bind_all("<Control-q>", self.close_app, add="+")
        root.bind_all("<Control-Q>", self.close_app, add="+")
        self._startup_job = root.after_idle(self.start_displays)
        # 计分计时器未运行时不安排刷新任务；单实例通知检测独立运行。

    def _create_audience_window(self):
        if self.audience_window is not None:
            return
        window = tk.Toplevel(self.root)
        # 在窗口首次映射前去掉独立任务栏入口。
        if sys.platform == "win32":
            try:
                configure_audience_window(window)
            except tk.TclError:
                lifecycle_log("audience tool window configuration failed")
        window.title("Whisker Photo Scoreboard v2.4.1 — " + self.tr("audience"))
        window.configure(bg="#101820")
        window.protocol("WM_DELETE_WINDOW", self.close_app)
        board = tk.Canvas(window, bg="#101820", highlightthickness=0)
        board.pack(fill="both", expand=True)
        self.audience_window, self.audience_board = window, board
        board.bind("<Configure>", self.redraw)
        window.bind("<KeyPress>", self.on_key)
        window.bind("<KeyRelease>", self._shortcut_release, add="+")
        window.bind("<FocusOut>", self._shortcut_focus_out, add="+")
        self._install_shortcut_bindtags(window)
        window.bind("<FocusIn>", self._on_root_activation, add="+")

    def _refresh_display_topology(self, reposition=True):
        """重新检测复制/扩展/拔插变化；不重建计分模型。"""
        if self._closing or self._changing_displays:
            return False
        # 队名与比赛设定记录了操作端左右映射，编辑期间暂缓改变它。
        # 结果展示也保持原有屏幕安排，关闭后立即重新检测。
        if self._inline_editor is not None or self.modal is not None or self._result_overlay is not None:
            return False
        monitors = get_monitors(self.root)
        if not monitors:
            return False
        secondary = (monitors[SECONDARY_MONITOR_INDEX]
                     if 0 < SECONDARY_MONITOR_INDEX < len(monitors) else None)
        changed = (monitors != self.monitors
                   or (secondary is not None) != (self.audience_window is not None))
        if not changed:
            return False
        self._changing_displays = True
        try:
            self._cancel_job("_dual_sync_job")
            self._dual_restore_requested = False
            self._dual_hidden_by_root = False
            self.monitors, self.primary, self.secondary = monitors, monitors[0], secondary
            if secondary is None:
                old, self.audience_window = self.audience_window, None
                self.audience_board = None
                if old is not None and old.winfo_exists():
                    old.destroy()
            elif self.audience_window is None:
                self._create_audience_window()
            self._dual_ready = sys.platform == "win32" and self.audience_window is not None
            self._dual_foreground = False
            self.shortcut_label.configure(text=self.shortcut_text())
            lifecycle_log("display topology refreshed: " + str(len(monitors)) + " logical monitors")
            if reposition:
                self._apply_display_mode(self.fullscreen)
            return True
        finally:
            self._changing_displays = False

    def _poll_display_topology(self):
        if sys.platform != "win32" or self._closing:
            return
        now = time.monotonic()
        if now < self._display_check_at:
            return
        self._display_check_at = now + 1.0
        # 只在本软件已被用户激活时重新布置窗口，避免抢其他程序焦点。
        if self._app_is_foreground() and self.root.state() not in ("iconic", "withdrawn"):
            self._refresh_display_topology()

    def _cancel_job(self, attr):
        job = getattr(self, attr, None)
        setattr(self, attr, None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass

    def _schedule_tick(self):
        if not self._closing and self.clock.running and self._tick_job is None:
            self._tick_job = self.root.after(200, self.tick)

    def close_app(self, event=None):
        """统一的退出入口：停止任务、解除锁定、销毁全部窗口及退出事件循环。"""
        if self._closing:
            return "break"
        self._closing = True
        lifecycle_log("close requested")
        if self._standalone:
            # 防止 Tk 原生清理或解释器退出异常后，自己的进程一直残留。
            # 不关闭其他进程，也不在正常使用期间启动超时计时。
            try:
                threading.Thread(target=shutdown_watchdog, daemon=True,
                                 name="WhiskerShutdownWatchdog").start()
            except RuntimeError:
                lifecycle_log("shutdown watchdog unavailable")
        try:
            self._cancel_job("_startup_job")
            self._cancel_job("_tick_job")
            self._cancel_job("_instance_job")
            self._cancel_job("_modal_restore_job")
            self._cancel_job("_inline_focus_job")
            self._cancel_job("_dual_sync_job")
            self._close_inline_editor()
            if self.clock.running:
                self.clock.toggle()
            if self._victory_animation is not None:
                self._victory_animation.cancel()
                self._victory_animation = None
            lifecycle_log("timers stopped")
            try:
                grabbed = self.root.grab_current()
                if grabbed is not None:
                    grabbed.grab_release()
            except tk.TclError:
                pass
            modal, self.modal = self.modal, None
            if modal is not None:
                try:
                    if modal.winfo_exists():
                        modal.destroy()
                        lifecycle_log("active modal destroyed during shutdown")
                except tk.TclError:
                    pass
            # 先清除图像引用，再由 Tk 递归销毁包含所有子窗口的根窗口。
            for board in (getattr(self, "board", None), self.audience_board):
                if board is not None:
                    cache = getattr(board, "_panel_image_cache", None)
                    if cache is not None:
                        try:
                            board.delete("all")
                        except tk.TclError:
                            pass
                        cache.clear()
            self.model.left_image = None
            self.model.right_image = None
            lifecycle_log("window resources released")
        except Exception as exc:
            lifecycle_log("cleanup exception: " + type(exc).__name__)
        finally:
            # 即使局部资源清理失败，也一定尝试完成两个退出步骤。
            try:
                self.root.quit()
                lifecycle_log("Tk quit requested")
            except tk.TclError:
                pass
            try:
                self.root.destroy()
                lifecycle_log("Tk windows destroyed")
            except tk.TclError:
                lifecycle_log("Tk already destroyed or unavailable")
        return "break"

    def report_callback_exception(self, exc_type, exc_value, exc_tb):
        # 记录错误类别及代码位置，不记录队名、比分、用户文件路径等内容。
        frames = traceback.extract_tb(exc_tb)
        locations = " > ".join(f"{frame.name}:{frame.lineno}" for frame in frames)
        lifecycle_log(f"Tk callback exception: {exc_type.__name__} at {locations}")
        if not self._closing:
            self._queue_modal_restore()

    def _poll_instance(self):
        self._instance_job = None
        if self._closing:
            return
        try:
            if self._instance.activation_pending():
                lifecycle_log("existing instance activation received")
                self._activation_requested = True
                self._queue_modal_restore()
            elif self.modal is not None and not self._native_dialog_depth:
                # 即使任务栏切换没有产生 Tk FocusIn，也只在本进程位于前台时
                # 检测主窗有无被遗留的弹窗锁定；绝不抢其他程序的焦点。
                if self._app_is_foreground() and self.root.state() not in ("iconic", "withdrawn"):
                    modal = self.modal
                    focus = modal.focus_get()
                    grabbed = self.root.grab_current()
                    if (not modal.winfo_viewable() or grabbed is None
                            or focus is None or focus.winfo_toplevel() is not modal):
                        self._queue_modal_restore()
        except (OSError, tk.TclError) as exc:
            lifecycle_log("activation polling error: " + type(exc).__name__)
        try:
            self._poll_display_topology()
        except (OSError, tk.TclError) as exc:
            lifecycle_log("display refresh error: " + type(exc).__name__)
        if self._dual_ready and self.audience_window is not None:
            try:
                self._poll_dual_activation()
            except (OSError, tk.TclError) as exc:
                lifecycle_log("dual activation error: " + type(exc).__name__)
        if not self._closing:
            self._instance_job = self.root.after(250, self._poll_instance)

    def _app_is_foreground(self):
        if sys.platform != "win32":
            return False
        u = ctypes.windll.user32
        foreground = u.GetForegroundWindow
        foreground.argtypes, foreground.restype = [], wintypes.HWND
        get_pid = u.GetWindowThreadProcessId
        get_pid.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        get_pid.restype = wintypes.DWORD
        hwnd = foreground()
        pid = wintypes.DWORD()
        return bool(hwnd and get_pid(hwnd, ctypes.byref(pid)) and pid.value == os.getpid())

    def _main_is_foreground(self):
        """判断激活的是裁判主窗口，而不是同进程的观众窗口。"""
        if sys.platform != "win32":
            return False
        u = ctypes.windll.user32
        fg = u.GetForegroundWindow
        fg.argtypes, fg.restype = [], wintypes.HWND
        ancestor = u.GetAncestor
        ancestor.argtypes, ancestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
        hwnd = fg()
        if not hwnd:
            return False
        root_id = self.root.winfo_id()
        return (ancestor(hwnd, 2) or hwnd) == (ancestor(root_id, 2) or root_id)

    def _desktop_is_foreground(self):
        """识别 Explorer 桌面，避免其显示期间主动提升观众窗口。"""
        if sys.platform != "win32":
            return False
        u = ctypes.windll.user32
        fg = u.GetForegroundWindow
        fg.argtypes, fg.restype = [], wintypes.HWND
        class_name = u.GetClassNameW
        class_name.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        class_name.restype = ctypes.c_int
        hwnd = fg()
        buf = ctypes.create_unicode_buffer(128)
        return bool(hwnd and class_name(hwnd, buf, len(buf))
                    and buf.value in ("Progman", "WorkerW"))

    def _display_sync_foreground(self):
        if getattr(self, "_result_overlay", None) is not None:
            return self._main_is_foreground()
        return self._app_is_foreground()

    def _on_dual_root_visibility(self, event):
        # Tk 的 Map/Unmap 会因子控件传播，只处理主顶层窗口本身。
        if event.widget is not self.root or not self._dual_ready or self._closing:
            return
        mapped = event.type == tk.EventType.Map
        lifecycle_log("dual control window mapped" if mapped else "dual control window unmapped")
        self._queue_dual_sync(restore=mapped)

    def _on_dual_root_focus(self, event):
        if not self._dual_ready or self._closing:
            return
        try:
            if event.widget.winfo_toplevel() is self.root:
                # 只有从其他程序重新切回，或观众窗口仍未显示时才安排恢复。
                foreground = self._display_sync_foreground()
                if foreground and (not self._dual_foreground or self._dual_hidden_by_root):
                    self._queue_dual_sync(restore=True)
                self._dual_foreground = foreground
        except tk.TclError:
            pass

    def _queue_dual_sync(self, restore=False):
        if (self._closing or not self._dual_ready
                or self.audience_window is None or sys.platform != "win32"):
            return
        self._dual_restore_requested |= restore
        if self._dual_sync_job is None:
            # 合并最小化、还原以及全屏切换过程中连续的 Map/Unmap。
            self._dual_sync_job = self.root.after(80, self._sync_dual_display)

    def _poll_dual_activation(self):
        if sys.platform != "win32" or self._closing or not self._dual_ready:
            return
        result_active = getattr(self, "_result_overlay", None) is not None
        foreground = self._display_sync_foreground()
        became_foreground = foreground and not self._dual_foreground
        self._dual_foreground = foreground
        root_visible = (self.root.state() not in ("iconic", "withdrawn")
                        and self.root.winfo_viewable())
        # Win+D 在某些 Windows 版本中仅更改窗口层级，而不触发 Tk Map。
        # 仅在软件重新成为前台时恢复，不能在显示桌面后自己跳出来。
        if not root_visible or (result_active and self._desktop_is_foreground()):
            self._dual_foreground = False
            if not self._dual_hidden_by_root:
                self._queue_dual_sync()
        elif foreground and (became_foreground or self._dual_hidden_by_root
                             or self.audience_window.state() in ("iconic", "withdrawn")
                             or not self.audience_window.winfo_viewable()):
            self._queue_dual_sync(restore=True)

    def _sync_dual_display(self):
        self._dual_sync_job = None
        restore, self._dual_restore_requested = self._dual_restore_requested, False
        audience = self.audience_window
        if self._closing or not self._dual_ready or audience is None:
            return
        try:
            if not audience.winfo_exists():
                return
            root_visible = (self.root.state() not in ("iconic", "withdrawn")
                            and self.root.winfo_viewable())
            result_active = getattr(self, "_result_overlay", None) is not None
            if not root_visible or (result_active and self._desktop_is_foreground()):
                if audience.state() != "withdrawn":
                    audience.withdraw()
                    lifecycle_log("audience hidden with control window or desktop")
                self._dual_hidden_by_root = True
                self._dual_foreground = False
                return
            if not restore:
                return
            # 胜利画面只在主窗口真正成为前台时恢复；观众端的激活不足以触发恢复。
            if not self._display_sync_foreground():
                return
            was_hidden = (self._dual_hidden_by_root or audience.state() in ("iconic", "withdrawn")
                          or not audience.winfo_viewable())
            focus = self.root.focus_get()
            if was_hidden:
                audience.deiconify()
                # 不重新定位主窗口；胜利画面恢复时重新覆盖副屏完整区域。
                audience.update_idletasks()
                if result_active:
                    position_audience_result_window(audience, self.secondary)
                elif bool(audience.attributes("-fullscreen")) != self.fullscreen:
                    position_window(audience, self.secondary, self.fullscreen)
                self._dual_hidden_by_root = False
                lifecycle_log("audience restored with control window")
            # 防止一次已排队的恢复操作与下一次 Win+D 竞争。
            if result_active and (self._desktop_is_foreground()
                    or self.root.state() in ("iconic", "withdrawn")
                    or not self.root.winfo_viewable()):
                audience.withdraw()
                self._dual_hidden_by_root = True
                self._dual_foreground = False
                return
            # 只对观众输出使用 NOACTIVATE；不建立新的焦点锁定。
            lift_without_activation(audience)
            if was_hidden and not self._native_dialog_depth and not result_active:
                # Tk 的 deiconify 可能暂时激活观众窗口；只在仍是本程序前台、
                # 且原焦点是主窗/弹窗时还给原控件。
                current = self.root.focus_get()
                if (self._app_is_foreground() and current is not None
                        and current.winfo_toplevel() is audience):
                    target = focus
                    if target is None or target.winfo_toplevel() is audience:
                        target = self._result_focus or self._inline_focus or self.modal or self.board
                    if target is not None and target.winfo_exists():
                        target.focus_force()
            lifecycle_log("dual audience raised without activation")
        except (OSError, tk.TclError) as exc:
            lifecycle_log("dual display synchronization failed: " + type(exc).__name__)

    def _log_editor_visibility(self, event):
        if event.widget is self.root and self._inline_editor is not None:
            lifecycle_log("main window " + ("mapped" if event.type == tk.EventType.Map else "unmapped")
                          + " while inline editor open")

    def _on_root_activation(self, event):
        if self._closing or self._restoring_modal:
            return
        result = getattr(self, "_result_overlay", None)
        if result is not None:
            try:
                if (event.widget.winfo_toplevel() is self.root
                        and self.root.state() not in ("iconic", "withdrawn")
                        and (sys.platform != "win32" or self._main_is_foreground())):
                    current = self.root.focus_get()
                    if (current is None or not str(current).startswith(str(result) + ".")):
                        if self._result_focus is not None and self._result_focus.winfo_exists():
                            self._result_focus.focus_set()
            except tk.TclError:
                pass
            return
        if self._inline_editor is not None:
            if self._native_dialog_depth:
                return
            try:
                if event.widget.winfo_toplevel() is self.root:
                    if not self._is_editor_widget(event.widget):
                        self._queue_inline_focus()
            except tk.TclError:
                pass
            return
        if self.modal is None:
            return
        try:
            top = event.widget.winfo_toplevel()
            if top is self.root or top is self.audience_window:
                self._queue_modal_restore()
        except tk.TclError:
            pass

    def _queue_modal_restore(self, event=None):
        if (not self._closing and not self._restoring_modal
                and self._modal_restore_job is None):
            try:
                self._modal_restore_job = self.root.after_idle(self._restore_modal)
            except tk.TclError:
                pass

    def _restore_modal(self):
        self._modal_restore_job = None
        if self._closing or self._restoring_modal:
            return
        if self._native_dialog_depth:
            if self._activation_requested and sys.platform == "win32":
                try:
                    # 原生颜色/选图窗口可能没有独立任务栏项目。
                    # 仅在用户再次启动时恢复其最后活动的 owned popup。
                    u = ctypes.windll.user32
                    ancestor = u.GetAncestor
                    ancestor.argtypes, ancestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
                    last_popup = u.GetLastActivePopup
                    last_popup.argtypes, last_popup.restype = [wintypes.HWND], wintypes.HWND
                    show = u.ShowWindow
                    show.argtypes, show.restype = [wintypes.HWND, ctypes.c_int], wintypes.BOOL
                    foreground = u.SetForegroundWindow
                    foreground.argtypes, foreground.restype = [wintypes.HWND], wintypes.BOOL
                    owner = self.modal or self.root
                    hwnd = ancestor(owner.winfo_id(), 2) or owner.winfo_id()
                    popup = last_popup(hwnd)
                    if popup and popup != hwnd:
                        show(popup, 9)
                        foreground(popup)
                        lifecycle_log("native dialog activation attempted")
                except (OSError, tk.TclError):
                    lifecycle_log("native dialog activation unavailable")
            # 保留请求，在原生对话框结束时正常恢复其父窗口。
            return
        force = self._activation_requested
        modal = self.modal
        self._restoring_modal = True
        try:
            # 原实例被再次启动时，解除主窗最小化；普通切换时不抢外部软件焦点。
            if force:
                self._activation_requested = False
                if self.root.state() in ("iconic", "withdrawn"):
                    self.root.deiconify()
                self.root.lift()
                self._queue_dual_sync(restore=True)
            if modal is None or not modal.winfo_exists():
                if self.modal is modal:
                    self.modal = None
                if force:
                    if self._result_overlay is not None:
                        target = self._result_focus or self._result_overlay
                        target.focus_force()
                    elif self._inline_editor is not None:
                        self._queue_inline_focus()
                        target = self._inline_focus or self._inline_editor
                        target.focus_force()
                    else:
                        self.board.focus_force()
                return
            if self.root.state() in ("iconic", "withdrawn"):
                return
            grabbed = self.root.grab_current()
            # 不干预 Tk 文件/颜色/菜单等其他活动的抓取。
            if grabbed is not None and grabbed.winfo_toplevel() is not modal:
                return
            if modal.state() in ("iconic", "withdrawn"):
                modal.deiconify()
            modal.lift()
            if modal.winfo_viewable():
                if grabbed is None:
                    modal.grab_set()
                    lifecycle_log("modal local grab restored")
                current = modal.focus_get()
                if force or current is None or current.winfo_toplevel() is not modal:
                    target = modal.focus_lastfor() or modal
                    if force:
                        target.focus_force()
                    else:
                        target.focus_set()
                if force:
                    lifecycle_log("active modal restored on duplicate launch")
            # 尚未映射时由该窗口的 Map 事件再恢复，不阻塞等待可见性。
        except tk.TclError as exc:
            lifecycle_log("modal restore error: " + type(exc).__name__)
        finally:
            self._restoring_modal = False

    def _native_dialog(self, function, **kwargs):
        self._native_dialog_depth += 1
        try:
            return function(**kwargs)
        finally:
            self._native_dialog_depth -= 1
            if not self._closing:
                self._queue_modal_restore()
                if self._inline_editor is not None:
                    self._queue_inline_focus()

    def _is_editor_widget(self, widget):
        editor = self._inline_editor
        if editor is None or widget is None:
            return False
        # Tk widget paths identify descendants without comparing OS window handles.
        return widget is editor or str(widget).startswith(str(editor) + ".")

    def _queue_inline_focus(self):
        if (not self._closing and not self._native_dialog_depth
                and self._inline_editor is not None and self._inline_focus_job is None):
            self._inline_focus_job = self.root.after_idle(self._restore_inline_focus)

    def _restore_inline_focus(self):
        self._inline_focus_job = None
        editor = self._inline_editor
        if self._closing or self._native_dialog_depth or editor is None:
            return
        try:
            # 不解除最小化、不抢其他程序前台；根窗口复原时子 Frame 同步复原。
            if self.root.state() in ("iconic", "withdrawn") or not editor.winfo_viewable():
                return
            current = self.root.focus_get()
            if not self._is_editor_widget(current):
                target = self._inline_focus or editor
                if target.winfo_exists():
                    target.focus_set()
                    lifecycle_log("inline editor focus restored")
        except tk.TclError:
            pass

    def _close_inline_editor(self):
        self._cancel_job("_inline_focus_job")
        editor, self._inline_editor = self._inline_editor, None
        self._inline_cancel_action = None
        self._inline_focus = None
        self._shortcut_capture = None
        self._shortcut_capture_widget = None
        if editor is None:
            return
        try:
            if editor.winfo_exists():
                editor.destroy()
                lifecycle_log("inline panel closed")
            if not self._closing:
                self.board.focus_set()
        except tk.TclError:
            pass

    def _cancel_inline_editor(self):
        """Esc 等同于取消；只有二次确认/平局提示需要回到上一级面板。"""
        action = getattr(self, "_inline_cancel_action", None)
        self._close_inline_editor()
        if action is not None and not self._closing:
            action()

    def _inline_action(self, editor, action=None):
        """仅当前面板有权提交操作；关闭后执行一次，防止重复记录。"""
        if self._closing or self._inline_editor is not editor:
            return
        self._close_inline_editor()
        if action is not None and not self._closing:
            action()

    def _create_inline_panel(self, title, log_kind, cancel_action=None, max_height=520, max_width=600):
        """复用队名编辑的结构：主窗内覆盖层、固定标题及按钮、可滚动内容。
        不新建顶层窗口，不使用 grab 或嵌套事件等待。
        """
        editor = tk.Frame(self.root, bg="#101820", takefocus=0)
        self._inline_editor = editor
        self._inline_cancel_action = cancel_action
        editor.place(x=0, y=0, relwidth=1, relheight=1)
        editor.lift()
        card = tk.Frame(editor, bg="#f4f6f8", highlightthickness=1,
                        highlightbackground="#40566A")
        header = tk.Frame(card, bg="#17456B", padx=16, pady=7)
        header.pack(side="top", fill="x")
        tk.Label(header, text=title, bg="#17456B", fg="#FFFFFF",
                 font=(self.family, 14, "bold"), wraplength=500, justify="left").pack(side="left")
        footer = ttk.Frame(card, padding=(14, 7))
        footer.pack(side="bottom", fill="x")
        body = ttk.Frame(card)
        body.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(body, orient="vertical")
        canvas = tk.Canvas(body, bg="#f4f6f8", highlightthickness=0,
                           yscrollcommand=scroll.set, takefocus=0)
        scroll.configure(command=canvas.yview, takefocus=False)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        panel = ttk.Frame(canvas, padding=(14, 8))
        body_item = canvas.create_window(0, 0, anchor="nw", window=panel)

        layout_job = None
        last_size = None

        def resize_card():
            nonlocal layout_job, last_size
            layout_job = None
            if not editor.winfo_exists():
                return
            width = max(1, min(max_width, editor.winfo_width()-24))
            # 使用内容的自然请求高度，而非固定卡片高度。
            height = max(1, min(max_height, editor.winfo_height()-24,
                header.winfo_reqheight() + footer.winfo_reqheight() +
                panel.winfo_reqheight() + 4))
            size = (width, height)
            if size != last_size:
                last_size = size
                card.place(relx=.5, rely=.5, anchor="center", width=width, height=height)
            # 只有内容超出视口才显示滚动条；保留固定底部按钮。
            available = height - header.winfo_reqheight() - footer.winfo_reqheight() - 4
            needs_scroll = panel.winfo_reqheight() > available + 2
            if needs_scroll and not scroll.winfo_manager():
                scroll.pack(side="right", fill="y", before=canvas)
            elif panel.winfo_reqheight() <= available and scroll.winfo_manager():
                scroll.pack_forget()
                canvas.yview_moveto(0)

        def queue_layout(event=None):
            nonlocal layout_job
            if layout_job is None and editor.winfo_exists():
                layout_job = editor.after_idle(resize_card)

        def body_size(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            queue_layout()

        def canvas_size(event):
            canvas.itemconfigure(body_item, width=event.width)
            body_size()

        def cancel_layout(event):
            nonlocal layout_job
            if event.widget is editor and layout_job is not None:
                try:
                    editor.after_cancel(layout_job)
                except tk.TclError:
                    pass
                layout_job = None

        editor.bind("<Configure>", lambda e: queue_layout() if e.widget is editor else None)
        editor.bind("<Map>", lambda e: (queue_layout(), self._queue_inline_focus()) if e.widget is editor else None)
        editor.bind("<Destroy>", cancel_layout, add="+")
        header.bind("<Configure>", queue_layout)
        footer.bind("<Configure>", queue_layout)
        panel.bind("<Configure>", body_size)
        canvas.bind("<Configure>", canvas_size)
        queue_layout()
        lifecycle_log("inline " + log_kind + " opened (no separate window or grab)")
        return editor, panel, footer, canvas

    def _setup_inline_panel_keys(self, editor, panel, canvas, focusables):
        """保持键盘焦点在编辑面板，Tab 循环并将当前控件滚动至可见。"""
        if self._inline_editor is not editor:
            return

        def remember_focus(event):
            widget = event.widget
            self._inline_focus = widget
            if str(widget).startswith(str(panel) + "."):
                top = widget.winfo_rooty() - panel.winfo_rooty()
                bottom = top + widget.winfo_height()
                height = max(1, panel.winfo_height())
                visible_top = canvas.canvasy(0)
                visible_bottom = visible_top + canvas.winfo_height()
                if top < visible_top:
                    canvas.yview_moveto(max(0, top-8) / height)
                elif bottom > visible_bottom:
                    canvas.yview_moveto(max(0, bottom-canvas.winfo_height()+8) / height)

        def tab_focus(event, backward=False):
            i = focusables.index(event.widget)
            focusables[(i + (-1 if backward else 1)) % len(focusables)].focus_set()
            return "break"

        def scroll_wheel(event):
            if event.delta:
                canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
                return "break"

        def bind_wheel(widget):
            widget.bind("<MouseWheel>", scroll_wheel, add="+")
            for child in widget.winfo_children():
                bind_wheel(child)

        for widget in focusables:
            widget.bind("<FocusIn>", remember_focus, add="+")
            widget.bind("<Tab>", tab_focus)
            widget.bind("<Shift-Tab>", lambda e: tab_focus(e, True))
            widget.bind("<ISO_Left_Tab>", lambda e: tab_focus(e, True))
        bind_wheel(canvas.master)
        self._inline_focus = focusables[0]
        self._queue_inline_focus()

    def _inline_message(self, title, message, log_kind, on_ok, on_cancel=None,
                        confirm=False, language_code=None, default_cancel=False):
        """二次确认和提示使用内嵌面板；语言确认可显示目标语言按钮。"""
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            title, log_kind, cancel_action=on_cancel, max_height=420)
        justify = self._language_justify(language_code)
        ttk.Label(panel, text=message, wraplength=500, justify=justify,
                  anchor="e" if justify == "right" else "w").pack(fill="x", pady=(8, 10))
        buttons = ttk.Frame(footer)
        buttons.pack(anchor="center")
        labels = self._language_labels(language_code or self.lang)
        yes = ttk.Button(buttons, text=labels["yes" if confirm else "ok"],
                         command=lambda: self._inline_action(editor, on_ok))
        yes.pack(side="left", padx=4)
        yes.bind("<Return>", lambda e: (yes.invoke(), "break")[1])
        focusables = [yes]
        if confirm:
            no = ttk.Button(buttons, text=labels["no"],
                            command=lambda: self._inline_action(editor, on_cancel))
            no.pack(side="left", padx=4)
            no.bind("<Return>", lambda e: (no.invoke(), "break")[1])
            focusables.append(no)
            if default_cancel:
                focusables.reverse()
        self._setup_inline_panel_keys(editor, panel, canvas, focusables)

    def _may_operate(self):
        if self._closing or getattr(self, "_result_overlay", None) is not None:
            return False
        if self._inline_editor is not None:
            self._queue_inline_focus()
            return False
        if self.modal is not None:
            self._queue_modal_restore()
            return False
        return True

    def tr(self, key, **kwargs):
        value = self._language_labels(self.lang)[key]
        return value.format(**kwargs) if kwargs else value

    def make_button(self, parent, key, command, row, col, compact=False):
        original = command
        def command():
            if self._may_operate():
                original()
        if compact:
            button = ttk.Button(parent, text=self.tr(key), command=command)
        else:
            button = tk.Button(parent, text=self.tr(key), command=command,
                               width=1, padx=4, pady=4, relief="groove", wraplength=100)
            button.bind("<Configure>", lambda e, b=button:
                        b.configure(wraplength=max(20, e.width-14)))
        button.grid(row=row, column=col, padx=2, pady=2, sticky="nsew")
        self.localized_widgets.append((button, key))
        return button

    def shortcut_text(self):
        mapping = self._shortcut_keys()
        # 主窗口始终显示实际配置，未分配的快捷键不占用空间。
        order = ("left_plus", "left_minus", "swap", "reset", "right_minus", "right_plus",
                 "timer_toggle", "reset_clock", "edit_names", "record", "settings", "fullscreen", "exit_fullscreen")
        return ("    ".join(shortcut_name(mapping[action]) + " " + self._shortcut_action_text(action)
                             for action in order if mapping[action] is not None)
                + "\n" + self.tr("direction" if self.secondary else "single"))

    def refresh_language(self):
        self.root.title("Whisker Photo Scoreboard v2.4.1 — " + self.tr("control"))
        if self.audience_window is not None:
            self.audience_window.title("Whisker Photo Scoreboard v2.4.1 — " + self.tr("audience"))
        for widget, key in self.localized_widgets:
            widget.configure(text=self.tr(key))
        self.timer_button.configure(text=self.tr("pause" if self.clock.running else "start"))
        self.lang_button.configure(text=self.tr("language") + " · " + self._language_name(self.lang))
        self.shortcut_label.configure(text=self.shortcut_text())
        if hasattr(self, "shortcut_button"):
            self.shortcut_button.configure(text=self._shortcut_title())

    def set_default_city_names(self, code):
        cities = self._language_labels(code)
        setattr(self.model, self.control_side("left") + "_name", cities["default_left"])
        setattr(self.model, self.control_side("right") + "_name", cities["default_right"])

    def _language_name(self, code):
        if code in LANGUAGE_NAMES:
            return LANGUAGE_NAMES[code]
        return self.language_packs.packs[code]["name"]

    def _language_labels(self, code):
        if code in TRANSLATIONS:
            return TRANSLATIONS[code]
        return self.language_packs.labels[code]

    def _custom_codes(self):
        store = getattr(self, "language_packs", None)
        return sorted(store.packs, key=lambda c: store.packs[c]["name"].casefold()) if store else []

    def _language_justify(self, code=None):
        code = code or self.lang
        store = getattr(self, "language_packs", None)
        if store and code in store.packs and store.packs[code]["direction"] == "rtl":
            return "right"
        return "left"

    def _custom_text(self, english, traditional, simplified=None):
        if self.lang in ("zh-TW", "yue"):
            return traditional
        if self.lang == "zh-CN":
            return simplified or traditional
        return english

    def _apply_language(self, code, previous=None):
        """切换语言或更新当前语言包；比赛数据及自订队名不受影响。"""
        if self._closing:
            return
        previous = previous or self._language_labels(self.lang)
        next_language = self._language_labels(code)
        if not self.names_customized:
            self.set_default_city_names(code)
        if self.model.title == previous["default_title"]:
            self.model.title = next_language["default_title"]
        self.lang = code
        self.refresh_language()
        self.redraw()
        self.board.focus_set()

    def _language_pack_message(self, message, title="Custom Languages"):
        self._inline_message(title, str(message), "language pack notice", self.show_language,
                             on_cancel=self.show_language)

    def _pick_language_pack(self, action):
        """选择源语言或已保存的自订语言；不创建独立的任务栏窗口。"""
        if not self._may_operate():
            return
        titles = {"edit": ("Edit Existing Language", "編輯現有語言", "编辑现有语言"),
                  "duplicate": ("Duplicate Language", "複製語言", "复制语言"),
                  "export": ("Export Language Pack", "匯出語言包", "导出语言包"),
                  "delete": ("Delete Custom Language", "刪除自訂語言", "删除自定义语言")}
        title = self._custom_text(*titles[action])
        custom = self._custom_codes()
        codes = custom if action == "delete" else list(LANGUAGE_NAMES) + custom
        if not codes:
            self._language_pack_message(self._custom_text("No saved custom languages.", "尚無已儲存的自訂語言。", "尚无已保存的自定义语言。"), title)
            return
        editor, panel, footer, canvas = self._create_inline_panel(title, "language pack picker",
                                                               cancel_action=self.show_language, max_width=640)
        ttk.Label(panel, text=self._custom_text("Choose a language:", "選擇語言：", "选择语言：")).pack(anchor="w", pady=(3, 5))
        options = [self._language_name(c) + (" — Custom" if c in custom else "") for c in codes]
        selected = ttk.Combobox(panel, values=options, state="readonly")
        selected.pack(fill="x", pady=(0, 8))
        selected.current(codes.index(self.lang) if self.lang in codes else 0)
        if action == "edit":
            ttk.Label(panel, text=self._custom_text(
                "Built-in languages are protected. Editing one creates an editable copy.",
                "內置語言受到保護，編輯時會建立可修改的副本。",
                "内置语言受到保护，编辑时会创建可修改的副本。"), wraplength=520).pack(fill="x")
        def proceed():
            index = selected.current()
            if index < 0 or index >= len(codes):
                return
            code = codes[index]
            if action in ("edit", "duplicate"):
                def edit():
                    if action == "edit" and code in self.language_packs.packs:
                        self._edit_custom_language(code)
                    else:
                        source = self.language_packs.packs.get(code)
                        name = self.language_packs.unique_name(self._language_name(code)[:69] + " (Custom)")
                        if source is not None:
                            pack = {**source, "name": name, "translations": dict(source["translations"])}
                        else:
                            pack = new_language_pack(name, code, TRANSLATIONS[code])
                        self._edit_custom_language(draft=pack)
                self._inline_action(editor, edit)
            elif action == "export":
                self._inline_action(editor, lambda: self._export_language_pack(code))
            else:
                self._inline_action(editor, lambda: self._confirm_delete_language_pack(code))
        go = ttk.Button(footer, text=title, command=proceed)
        back = ttk.Button(footer, text=self.tr("cancel"), command=lambda: self._inline_action(editor, self.show_language))
        go.pack(side="left", padx=4); back.pack(side="right", padx=4)
        for button in (go, back):
            button.bind("<Return>", lambda e, b=button: (b.invoke(), "break")[1])
        self._setup_inline_panel_keys(editor, panel, canvas, [selected, go, back])

    def _edit_custom_language(self, code=None, draft=None):
        if not self._may_operate():
            return
        store = self.language_packs
        if code is not None:
            if code not in store.packs:
                self._language_pack_message("Custom language not found.")
                return
            draft = store.packs[code]
        draft = draft or new_language_pack()
        title = self._custom_text("Custom Language Editor", "自訂語言編輯器", "自定义语言编辑器")
        editor, panel, footer, canvas = self._create_inline_panel(
            title, "custom language editor", cancel_action=self.show_language, max_height=760, max_width=960)
        focusables = []
        text_fields = {}
        protected_fields = {}
        variables = {}
        reference_labels = {}
        # 中文管理界面与英文管理界面；翻译字段本身可填任意 Unicode 文字。
        ttk.Label(panel, text=self._custom_text("Language name", "語言名稱", "语言名称")).pack(anchor="w")
        name_var = tk.StringVar(master=editor, value=draft["name"])
        name_entry = ttk.Entry(panel, textvariable=name_var)
        name_entry.pack(fill="x", pady=(2, 7))
        focusables.append(name_entry)
        ttk.Label(panel, text=self._custom_text("Reference language", "參考語言", "参考语言")).pack(anchor="w")
        base_codes = ["en"] + [c for c in LANGUAGE_NAMES if c != "en"]
        reference = ttk.Combobox(panel, state="readonly",
                                 values=[LANGUAGE_NAMES[c] for c in base_codes])
        reference.current(base_codes.index(draft.get("base", "en")))
        reference.pack(fill="x", pady=(2, 7))
        focusables.append(reference)
        ttk.Label(panel, text=self._custom_text("Text direction / alignment", "文字方向／對齊", "文字方向／对齐")).pack(anchor="w")
        direction = ttk.Combobox(panel, state="readonly", values=("Left to right", "Right to left"))
        direction.current(1 if draft.get("direction") == "rtl" else 0)
        direction.pack(fill="x", pady=(2, 7))
        focusables.append(direction)
        ttk.Label(panel, text=self._custom_text(
            "Blank fields use English. Blue labels are protected match data. Translate the text around them; use the order selector to rearrange them.",
            "留空的欄位使用英文。藍色標籤是受保護的動態資料；請只翻譯標籤前後的文字，並可調整資料排列順序。",
            "留空的字段使用英文。蓝色标签是受保护的动态资料；请只翻译标签前后的文字，并可调整资料排列顺序。"),
            wraplength=760, justify="left").pack(fill="x", pady=(2, 8))
        preview = tk.Frame(panel, bg="#101820", padx=8, pady=8)
        preview.pack(fill="x", pady=(0, 8))
        tk.Label(preview, text=self._custom_text("Live Preview", "即時預覽", "实时预览"),
                 bg="#101820", fg="#78C8EC", font=(self.family, 12, "bold")).pack(fill="x")
        preview_title = tk.Label(preview, bg="#101820", fg="#FFFFFF", wraplength=680)
        preview_title.pack(fill="x", pady=3)
        preview_teams = tk.Frame(preview, bg="#101820")
        preview_teams.pack(fill="x")
        preview_left = tk.Label(preview_teams, bg="#17456B", fg="#FFFFFF", font=(self.family, 15, "bold"), wraplength=280)
        preview_right = tk.Label(preview_teams, bg="#8B302F", fg="#FFFFFF", font=(self.family, 15, "bold"), wraplength=280)
        preview_left.pack(side="left", fill="both", expand=True, padx=2, pady=2)
        preview_right.pack(side="left", fill="both", expand=True, padx=2, pady=2)
        preview_confirm = tk.Label(preview, fg="#DCE4EB", bg="#101820", wraplength=680, justify="left")
        preview_confirm.pack(fill="x", pady=(5, 0))
        preview_switch = tk.Label(preview, fg="#9FE0C4", bg="#101820", wraplength=680, justify="left")
        preview_switch.pack(fill="x", pady=(5, 0))

        progress_line = ttk.Frame(footer)
        progress_line.pack(fill="x", pady=(0, 3))
        progress = ttk.Label(progress_line, text="")
        progress.pack(side="left", fill="x", expand=True)
        preview_button = ttk.Button(progress_line, text=self._custom_text("Preview ↑", "預覽 ↑", "预览 ↑"),
                                    command=lambda: canvas.yview_moveto(0))
        preview_button.pack(side="right", padx=2)
        preview_button.bind("<Return>", lambda e: (preview_button.invoke(), "break")[1])
        message = ttk.Label(footer, text="", foreground="#9A2B26", wraplength=760, justify="left")
        message.pack(fill="x")
        rows = ttk.Frame(panel)
        rows.pack(fill="x")
        rows.columnconfigure(0, weight=1, uniform="translation")
        rows.columnconfigure(1, weight=2, uniform="translation")
        ttk.Label(rows, text=self._custom_text("Reference / field", "參考譯文／欄位", "参考译文／字段"),
                  font=(self.family, 11, "bold")).grid(row=0, column=0, sticky="w", padx=4)
        ttk.Label(rows, text=self._custom_text("Custom translation", "自訂譯文", "自定义译文"),
                  font=(self.family, 11, "bold")).grid(row=0, column=1, sticky="w", padx=4)
        keys = ["default_left", "default_right", "default_title"] + [
            k for k in TRANSLATIONS["en"] if k not in
            HIDDEN_LANGUAGE_EDITOR_KEYS.union(("default_left", "default_right", "default_title"))]
        # Old language packs retain their four legacy values, but no editor
        # or progress counter exposes them.
        hidden_values = {k: v for k, v in draft["translations"].items() if k in HIDDEN_LANGUAGE_EDITOR_KEYS}
        source = TRANSLATIONS[base_codes[reference.current()]]
        field_titles = {
            "default_left": "Default Team A", "default_right": "Default Team B",
            "default_title": "Default Match Title", "confirm": "Game Recording Confirmation",
            "help": "Dual-Monitor Instructions", "game": "Game Number",
            "confirm_language": "Language Switch Confirmation",
        }
        def reference_text(key, text):
            if key in FORMATTED_LANGUAGE_KEYS:
                literals, tokens = split_protected_template(key, text)
                text = literals[0]
                for token, literal in zip(tokens, literals[1:]):
                    text += "〔" + self._custom_text(*PROTECTED_PLACEHOLDER_NAMES[token]) + "〕" + literal
            return f"{field_titles.get(key, key.replace('_', ' ').capitalize())} ({key})\n{text}"
        for row, key in enumerate(keys, 1):
            ref_label = ttk.Label(rows, text=reference_text(key, source[key]), wraplength=290, justify="left")
            ref_label.grid(row=row, column=0, sticky="nw", padx=(4, 8), pady=4)
            reference_labels[key] = ref_label
            value = draft["translations"].get(key, "")
            if key in FORMATTED_LANGUAGE_KEYS:
                protected = ProtectedTemplateEditor(rows, key, value, self._custom_text, self.family)
                protected_fields[key] = protected
                protected.frame.grid(row=row, column=1, sticky="ew", padx=4, pady=4)
                focusables.extend(protected.focusables)
                continue
            if key == "help" or len(TRANSLATIONS["en"][key]) > 75:
                field = tk.Text(rows, height=4, width=1, wrap="word", font=(self.family, 10),
                                undo=True, relief="solid", bd=1)
                field.insert("1.0", value)
                field.edit_modified(False)
                text_fields[key] = field
            else:
                var = tk.StringVar(master=editor, value=value)
                field = ttk.Entry(rows, textvariable=var, width=1)
                variables[key] = var
            field.grid(row=row, column=1, sticky="ew", padx=4, pady=4)
            focusables.append(field)

        # 随窗口宽度改变参考译文、预览及错误提示的换行宽度。
        reference_width = None
        def reflow_references(event):
            nonlocal reference_width
            width = max(90, event.width // 3 - 20)
            if width != reference_width:
                reference_width = width
                for label in reference_labels.values():
                    label.configure(wraplength=width)
        rows.bind("<Configure>", reflow_references, add="+")
        preview.bind("<Configure>", lambda e: (
            preview_title.configure(wraplength=max(100, e.width - 20)),
            preview_confirm.configure(wraplength=max(100, e.width - 20)),
            preview_switch.configure(wraplength=max(100, e.width - 20)),
            preview_left.configure(wraplength=max(80, e.width // 2 - 20)),
            preview_right.configure(wraplength=max(80, e.width // 2 - 20))), add="+")
        footer.bind("<Configure>", lambda e: message.configure(
            wraplength=max(100, e.width - 28)), add="+")

        def value_for(key):
            if key in protected_fields:
                return protected_fields[key].get()
            if key in text_fields:
                return text_fields[key].get("1.0", "end-1c")
            return variables[key].get()

        def values():
            return {key: value_for(key) for key in keys}

        def set_values(mapping):
            for key in keys:
                if key in protected_fields:
                    protected_fields[key].set(mapping.get(key, ""))
                elif key in text_fields:
                    text_fields[key].delete("1.0", "end")
                    text_fields[key].insert("1.0", mapping.get(key, ""))
                    text_fields[key].edit_modified(False)
                else:
                    variables[key].set(mapping.get(key, ""))

        def update_preview(*args):
            if self._closing or self._inline_editor is not editor:
                return
            valid = {}
            invalid = 0
            for key in keys:
                try:
                    result = validate_translation(key, value_for(key))
                    if result:
                        valid[key] = result
                except LanguagePackError:
                    invalid += 1
            count = len(valid)
            progress.configure(text=self._custom_text("Translation progress", "翻譯進度", "翻译进度") +
                               f": {count}/{len(keys)}   •   {len(keys)-count-invalid} English fallback   •   {invalid} invalid")
            effective = {**TRANSLATIONS["en"], **valid}
            preview_title.configure(text=effective["default_title"] + "   |   " + effective["game"].format(game=6))
            preview_left.configure(text=effective["default_left"] + "\n2")
            preview_right.configure(text=effective["default_right"] + "\n0")
            preview_confirm.configure(text=effective["confirm"].format(
                winner=effective["default_left"], game=6, score="2 : 0"),
                justify="right" if direction.current() == 1 else "left")
            preview_switch.configure(text=effective["confirm_language"].format(
                language=name_var.get().strip() or self._custom_text("Custom Language", "自訂語言", "自定义语言")),
                justify="right" if direction.current() == 1 else "left")

        def modified(event):
            field = event.widget
            if field.edit_modified():
                field.edit_modified(False)
                if direction.current() == 1:
                    field.tag_add("custom-direction", "1.0", "end")
                update_preview()

        def change_reference(event=None):
            selected = base_codes[max(0, reference.current())]
            for key, label in reference_labels.items():
                label.configure(text=reference_text(key, TRANSLATIONS[selected][key]))

        def change_direction(event=None):
            justify = "right" if direction.current() == 1 else "left"
            for field in focusables:
                if isinstance(field, ttk.Entry) and not isinstance(field, ttk.Combobox):
                    field.configure(justify=justify)
            for protected in protected_fields.values():
                protected.set_direction(justify)
            for field in text_fields.values():
                field.tag_configure("custom-direction", justify=justify)
                field.tag_add("custom-direction", "1.0", "end")
            update_preview()

        def restore_defaults():
            # 只修改当前草稿，保存前不会更改已保存的语言包。
            set_values(TRANSLATIONS[base_codes[max(0, reference.current())]])
            message.configure(text=self._custom_text("Reference translations restored in draft.", "已將參考譯文恢復至草稿。", "已将参考译文恢复至草稿。"))
            change_direction()

        def save(apply=False):
            if self._closing or self._inline_editor is not editor:
                return
            previous = self._language_labels(self.lang)
            try:
                pack = new_language_pack(name_var.get(), base_codes[max(0, reference.current())],
                                         {**hidden_values, **values()}, "rtl" if direction.current() == 1 else "ltr")
                saved = store.save(pack, code)
            except (OSError, LanguagePackError) as exc:
                message.configure(text=str(exc))
                return
            def after_save():
                if saved == self.lang:
                    self._apply_language(saved, previous)
                    self.show_language()
                elif apply:
                    self.set_language(saved)
                else:
                    self.show_language()
            self._inline_action(editor, after_save)

        focusables.append(preview_button)
        controls = ttk.Frame(footer)
        controls.pack(fill="x", pady=(3, 0))
        specs = [
            (self._custom_text("Restore Defaults", "恢復預設譯文", "恢复默认译文"), restore_defaults),
            (self._custom_text("Save", "儲存", "保存"), save),
            (self._custom_text("Save & Apply", "儲存並套用", "保存并应用"), lambda: save(True)),
            (self.tr("cancel"), lambda: self._inline_action(editor, self.show_language))]
        for label, command in specs:
            button = ttk.Button(controls, text=label, command=command)
            button.pack(side="left", expand=True, fill="x", padx=2)
            button.bind("<Return>", lambda e, b=button: (b.invoke(), "break")[1])
            focusables.append(button)
        traces = [(variable, variable.trace_add("write", update_preview))
                  for variable in [name_var, *variables.values()]]
        for protected in protected_fields.values():
            protected.callback = update_preview
        def release_traces(event):
            if event.widget is editor:
                for variable, token in traces:
                    try:
                        variable.trace_remove("write", token)
                    except tk.TclError:
                        pass
        editor.bind("<Destroy>", release_traces, add="+")
        for field in text_fields.values():
            field.bind("<<Modified>>", modified, add="+")
        reference.bind("<<ComboboxSelected>>", change_reference)
        direction.bind("<<ComboboxSelected>>", change_direction)
        change_direction()
        self._setup_inline_panel_keys(editor, panel, canvas, focusables)

    def _import_language_pack(self):
        if not self._may_operate():
            return
        try:
            path = self._native_dialog(filedialog.askopenfilename, parent=self.root,
                    title="Import Language Pack", filetypes=[("JSON Language Pack", "*.json"), ("All files", "*.*")])
            if self._closing:
                return
            if path:
                self.language_packs.import_file(path)
        except (OSError, LanguagePackError, tk.TclError) as exc:
            self._language_pack_message(str(exc), "Import Language Pack")
            return
        self.show_language()

    def _export_language_pack(self, code):
        if not self._may_operate():
            return
        try:
            path = self._native_dialog(filedialog.asksaveasfilename, parent=self.root,
                    title="Export Language Pack", defaultextension=".json",
                    initialfile="Whisker-Language-Pack.json", filetypes=[("JSON Language Pack", "*.json")])
            if self._closing:
                return
            if path:
                destination = Path(path).resolve()
                # Users must not overwrite managed packs through the export dialog.
                if destination.parent == self.language_packs.directory.resolve():
                    raise LanguagePackError("Export to a different folder. Managed language packs are protected.")
                self.language_packs.export_file(code, destination)
        except (OSError, LanguagePackError, tk.TclError) as exc:
            self._language_pack_message(str(exc), "Export Language Pack")
            return
        self.show_language()

    def _confirm_delete_language_pack(self, code):
        if code == self.lang:
            self._language_pack_message(self._custom_text(
                "Switch to another language before deleting the active language.",
                "請先切換到其他語言，再刪除目前使用中的自訂語言。",
                "请先切换到其他语言，再删除当前使用中的自定义语言。"))
            return
        def remove():
            try:
                self.language_packs.delete(code)
            except (OSError, LanguagePackError) as exc:
                self._language_pack_message(str(exc))
                return
            self.show_language()
        self._inline_message("Delete Custom Language", f"Delete {self._language_name(code)}? This removes the saved local language pack.",
                             "delete language pack", remove, on_cancel=self.show_language, confirm=True)

    def show_language(self):
        """按洲和分区展示内置语言选项，保持在主窗口内。"""
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            self.tr("language"), "language selection", max_height=760, max_width=820)
        # 地区标题在英文、简体中文、繁体中文及粤语界面使用对应语言；
        # 其他语言采用统一英文地理名称，语言按钮始终显示本族语名称。
        locale = 1 if self.lang in ("zh-TW", "yue") else 2 if self.lang == "zh-CN" else 0
        focusables = []

        def language_button(parent, code):
            current = code == self.lang
            button = ttk.Button(parent, text=("✓ " if current else "") + self._language_name(code),
                command=lambda c=code: self._inline_action(editor, lambda: self.set_language(c)))
            if current:
                button.state(["disabled"])
            else:
                focusables.append(button)
                button.bind("<Return>", lambda e, b=button: (b.invoke(), "break")[1])
            return button

        total_text = (
            f"{BUILTIN_LANGUAGE_COUNT} built-in language options",
            f"內置 {BUILTIN_LANGUAGE_COUNT} 種語言選項",
            f"内置 {BUILTIN_LANGUAGE_COUNT} 种语言选项")[locale]
        ttk.Label(panel, text=total_text, font=(self.family, 10, "bold"),
                  foreground="#36566F").pack(anchor="w", padx=4, pady=(0, 5))
        # 英文是启动时的预设语言；顶部为快捷入口，西欧仍保留同一个语言选项。
        # 该入口不计入各洲统计或内置语言的总数。
        tk.Label(panel, text=("Default Language", "預設語言", "预设语言")[locale],
                 bg="#17456B", fg="#FFFFFF", font=(self.family, 13, "bold"),
                 anchor="w", padx=10, pady=5).pack(fill="x", pady=(0, 3))
        defaults = ttk.Frame(panel)
        defaults.pack(fill="x", pady=(0, 5))
        language_button(defaults, "en").pack(fill="x", padx=4, pady=2, ipady=4)
        custom_codes = self._custom_codes()
        custom_heading = self._custom_text("Custom Languages", "自訂語言", "自定义语言")
        tk.Label(panel, text=f"{custom_heading} ({len(custom_codes)})",
                 bg="#17456B", fg="#FFFFFF", font=(self.family, 13, "bold"),
                 anchor="w", padx=10, pady=5).pack(fill="x", pady=(7, 3))
        custom_controls = ttk.Frame(panel)
        custom_controls.pack(fill="x")
        for col in range(2):
            custom_controls.columnconfigure(col, weight=1, uniform="custom_language")
        actions = [
            (self._custom_text("Create Custom Language", "建立自訂語言", "创建自定义语言"), self._edit_custom_language),
            (self._custom_text("Edit Existing Language", "編輯現有語言", "编辑现有语言"), lambda: self._pick_language_pack("edit")),
            (self._custom_text("Import Language Pack", "匯入語言包", "导入语言包"), self._import_language_pack),
            (self._custom_text("Export Language Pack", "匯出語言包", "导出语言包"), lambda: self._pick_language_pack("export")),
            (self._custom_text("Duplicate Language", "複製語言", "复制语言"), lambda: self._pick_language_pack("duplicate")),
            (self._custom_text("Delete Custom Language", "刪除自訂語言", "删除自定义语言"), lambda: self._pick_language_pack("delete")),
        ]
        for index, (label, action) in enumerate(actions):
            button = ttk.Button(custom_controls, text=label,
                command=lambda fn=action: self._inline_action(editor, fn))
            button.grid(row=index//2, column=index%2, sticky="ew", padx=4, pady=2, ipady=4)
            if index == 5 and not custom_codes:
                button.state(["disabled"])
            else:
                focusables.append(button)
                button.bind("<Return>", lambda e, b=button: (b.invoke(), "break")[1])
        if custom_codes:
            ttk.Label(panel, text=self._custom_text("Saved languages", "已儲存的語言", "已保存的语言"),
                      font=(self.family, 10, "bold"), foreground="#36566F").pack(anchor="w", padx=6, pady=(5, 1))
            saved = ttk.Frame(panel)
            saved.pack(fill="x")
            for col in range(2):
                saved.columnconfigure(col, weight=1, uniform="custom_language")
            for index, code in enumerate(custom_codes):
                language_button(saved, code).grid(row=index//2, column=index%2,
                    sticky="ew", padx=4, pady=2, ipady=4)
        else:
            ttk.Label(panel, text=self._custom_text("No saved custom languages.", "尚無已儲存的自訂語言。", "尚无已保存的自定义语言。")).pack(anchor="w", padx=6, pady=3)
        store = getattr(self, "language_packs", None)
        if store and store.skipped:
            ttk.Label(panel, text=f"{store.skipped} invalid or unreadable language pack(s) skipped.",
                      foreground="#9A2B26", wraplength=700).pack(fill="x", padx=6)
        for continent, traditional, simplified, regions in LANGUAGE_GROUPS:
            total = sum(len(codes) for _, _, _, codes in regions)
            title = (continent, traditional, simplified)[locale]
            if locale == 1:
                heading = f"{title} — {total} 種語言"
            elif locale == 2:
                heading = f"{title} — {total} 种语言"
            else:
                heading = f"{title} — {total} {'language' if total == 1 else 'languages'}"
            tk.Label(panel, text=heading, bg="#17456B", fg="#FFFFFF",
                     font=(self.family, 13, "bold"), anchor="w",
                     padx=10, pady=5).pack(fill="x", pady=(10, 3))
            for region, rtraditional, rsimplified, codes in regions:
                if region:
                    ttk.Label(panel, text=(region, rtraditional, rsimplified)[locale],
                              font=(self.family, 10, "bold"), foreground="#36566F").pack(
                                  fill="x", padx=6, pady=(5, 1))
                choices = ttk.Frame(panel)
                choices.pack(fill="x", pady=(0, 3))
                for col in range(2):
                    choices.columnconfigure(col, weight=1, uniform="language_choices")
                for index, code in enumerate(codes):
                    button = language_button(choices, code)
                    button.grid(row=index//2, column=index%2, sticky="ew",
                                padx=4, pady=2, ipady=4)
        cancel = ttk.Button(footer, text=self.tr("cancel"),
                            command=lambda: self._inline_action(editor))
        cancel.pack(anchor="e")
        cancel.bind("<Return>", lambda e: (cancel.invoke(), "break")[1])
        focusables.append(cancel)
        self._setup_inline_panel_keys(editor, panel, canvas, focusables)

    def set_language(self, code):
        if not self._may_operate() or code == self.lang or (
                code not in LANGUAGE_NAMES and code not in self._custom_codes()):
            return
        target = self._language_labels(code)
        self._inline_message(target["language"],
            target["confirm_language"].format(language=self._language_name(code)),
            "language confirmation", lambda: self._apply_language(code), on_cancel=self.show_language,
            confirm=True, language_code=code)

    def dialog(self, title):
        window = tk.Toplevel(self.root)
        window.withdraw()
        window.title(title)
        window.transient(self.root)
        window.configure(bg="#f4f6f8")
        self.modal = window
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.bind("<Escape>", lambda e: window.destroy())
        window.bind("<Map>", lambda e: self._queue_modal_restore() if e.widget is window else None, add="+")
        window.bind("<Destroy>", lambda e: self._modal_destroyed(e, window), add="+")
        lifecycle_log("modal opened")
        return window

    def _modal_destroyed(self, event, window):
        if event.widget is not window:
            return
        if self.modal is window:
            self.modal = None
            lifecycle_log("modal closed")
        if not self._closing:
            try:
                self.board.focus_set()
            except tk.TclError:
                pass

    def show_dialog(self, window):
        """显示并设置局部 grab，不用 wait_visibility 阻塞事件循环。"""
        if self._closing:
            return False
        try:
            # 完成布局后再定位，避免弹窗先出现在其他荧幕。
            self.root.update_idletasks()
            window.update_idletasks()
            width, height = window.winfo_reqwidth(), window.winfo_reqheight()
            x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
            y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
            window.geometry(f"{width}x{height}+0+0")
            window.deiconify()
            window.update_idletasks()
            if sys.platform == "win32":
                # 使用真实桌面坐标，兼容负坐标及多荧幕。
                user32 = ctypes.windll.user32
                ancestor = user32.GetAncestor
                ancestor.argtypes = [wintypes.HWND, wintypes.UINT]
                ancestor.restype = wintypes.HWND
                move = user32.SetWindowPos
                move.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int,
                                 ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
                move.restype = wintypes.BOOL
                hwnd = ancestor(window.winfo_id(), 2) or window.winfo_id()
                if not move(hwnd, None, x, y, 0, 0, 0x0015):
                    window.geometry(f"{width}x{height}{x:+d}{y:+d}")
            else:
                window.geometry(f"{width}x{height}{x:+d}{y:+d}")
            self._restore_modal()
            self._queue_modal_restore()
            return True
        except tk.TclError:
            if not self._closing:
                lifecycle_log("modal display failed")
                raise
            return False

    def wait_dialog(self, window):
        """仅需要同步确认结果的对话框使用 wait_window；根窗口销毁即结束。"""
        try:
            if self.show_dialog(window) and not self._closing and window.winfo_exists():
                self.root.wait_window(window)
        except tk.TclError:
            if not self._closing:
                raise
        finally:
            try:
                if window.winfo_exists():
                    window.destroy()
            except tk.TclError:
                pass
            if self.modal is window:
                self.modal = None

    def notice(self, title, body, confirm=False, language_code=None):
        if self._closing:
            return False
        labels = self._language_labels(language_code or self.lang)
        result = False
        window = self.dialog(title)
        panel = ttk.Frame(window, padding=20)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=body, wraplength=430, justify="left").pack(fill="x", pady=(0, 18))
        def accept():
            nonlocal result
            result = True
            window.destroy()
        buttons = ttk.Frame(panel)
        buttons.pack(anchor="e")
        ttk.Button(buttons, text=labels["yes" if confirm else "ok"], command=accept).pack(side="left")
        if confirm:
            ttk.Button(buttons, text=labels["no"], command=window.destroy).pack(side="left", padx=(8, 0))
        window.bind("<Return>", lambda e: accept())
        self.wait_dialog(window)
        return result

    def show_about(self):
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            self.tr("about"), "about", max_height=660, max_width=850)
        panel_bg = "#121A20"
        content = tk.Frame(panel, bg=panel_bg, padx=22, pady=18)
        content.pack(fill="both", expand=True)
        labels = []

        def rounded_rect(target, x1, y1, x2, y2, radius, color):
            return target.create_polygon(
                x1 + radius, y1, x2 - radius, y1, x2, y1,
                x2, y1 + radius, x2, y2 - radius, x2, y2,
                x2 - radius, y2, x1 + radius, y2, x1, y2,
                x1, y2 - radius, x1, y1 + radius, x1, y1,
                smooth=True, splinesteps=24, fill=color, outline="")

        def line(value, size, color, pad=5, bold=False):
            label = tk.Label(content, text=value, bg=panel_bg, fg=color,
                             font=(self.family, size, "bold" if bold else "normal"),
                             wraplength=450, justify="center")
            label.pack(fill="x", pady=pad)
            labels.append(label)
            return label

        def resize_labels(event):
            # 主窗变窄或 DPI 改变时，文字随内容区换行。
            width = max(100, event.width - 52)
            for label in labels:
                if int(label.cget("wraplength")) != width:
                    label.configure(wraplength=width)

        content.bind("<Configure>", resize_labels)
        kofi_url = "https://ko-fi.com/whisker76coconut"

        def open_kofi(event=None):
            if self._closing or self._inline_editor is not editor:
                return "break"
            try:
                if not webbrowser.open_new_tab(kofi_url):
                    raise RuntimeError("No browser available")
                link_hint.configure(text="")
                link_hint.pack_forget()
            except Exception:
                # 浏览器无法打开时在本面板内显示原链接，不再弹出原生消息窗。
                link_hint.configure(text="Please open this link in your browser:\n" + kofi_url)
                link_hint.pack(fill="x", pady=(0, 2))
                lifecycle_log("Ko-fi browser unavailable")
            return "break"

        def band(text, fill, color, command=None):
            height = 54 if command else 48
            strip = tk.Canvas(content, width=1, height=height,
                              bg=panel_bg, bd=0, highlightthickness=0,
                              takefocus=bool(command), cursor="hand2" if command else "")
            strip.pack(fill="x", pady=(5, 5))
            state = {"hover": False, "focus": False}

            def redraw_band(event=None):
                w = strip.winfo_width()
                h = strip.winfo_height()
                if w < 3 or h < 3:
                    return
                strip.delete("all")
                radius = min(10, (w-2)/2, (h-2)/2)
                background = "#FFE34C" if command and state["hover"] else fill
                rounded_rect(strip, 1, 1, w-1, h-1, radius, background)
                strip.create_text(w/2, h/2, text=text, fill=color,
                                  width=max(1, w-14),
                                  font=(self.family, 13, "bold"))
                if command and state["focus"]:
                    strip.create_rectangle(3, 3, w-3, h-3,
                        outline="#151515", width=2, dash=(4, 3))

            def update_state(key, value):
                state[key] = value
                redraw_band()

            strip.bind("<Configure>", redraw_band)
            if command:
                strip.bind("<Button-1>", command)
                strip.bind("<Return>", command)
                strip.bind("<space>", command)
                strip.bind("<Enter>", lambda e: update_state("hover", True))
                strip.bind("<Leave>", lambda e: update_state("hover", False))
                strip.bind("<FocusIn>", lambda e: update_state("focus", True))
                strip.bind("<FocusOut>", lambda e: update_state("focus", False))
            return strip

        line("Whisker Photo Scoreboard v2.4.1", 20, "#78C8EC", (2, 10), True)
        line(f"{BUILTIN_LANGUAGE_COUNT} Language Options · Six Continents · One World",
             12, "#78C8EC", (0, 5), True)
        line("Unlimited Possibilities with Custom Language Support.",
             11, "#9FE0C4", (0, 10))
        line("Developed by Whisker", 14, "#FFFFFF", (0, 12))
        line("This software is provided free of charge.", 13, "#9FE0C4", (0, 15))
        tk.Frame(content, bg="#40566A", height=2).pack(fill="x", pady=(2, 12))
        line("If you find this software useful, consider supporting its continued development.",
             12, "#DCE4EB", (0, 5))
        band("♡ Support the Developer", "#164365", "#FFFFFF")
        coffee = band("☕ Buy Me a Coffee", "#FFD900", "#151515", open_kofi)
        line("Powered by Ko-fi", 10, "#A5B4BF", (3, 2))
        link_hint = line("", 10, "#F4D88D", (0, 2))
        link_hint.pack_forget()
        line("© 2026 Whisker. All rights reserved.", 11, "#CAD4DD", (5, 0))
        ok = ttk.Button(footer, text=self.tr("ok"),
                        command=lambda: self._inline_action(editor))
        ok.pack(anchor="e")
        ok.bind("<Return>", lambda e: (ok.invoke(), "break")[1])
        # 默认聚焦关闭按钮，避免误触 Enter 时打开捐赠网页。
        self._setup_inline_panel_keys(editor, panel, canvas, [ok, coffee])

    def _shortcut_keys(self):
        store = getattr(self, "shortcut_store", None)
        return store.keys if store is not None else SHORTCUT_KEYS

    def _shortcut_action_text(self, action):
        if action == "timer_toggle":
            return self.tr("start") + " / " + self.tr("pause")
        return self.tr(action)

    def _shortcut_title(self):
        return "Shortcuts" if self.lang == "en" else self.tr("shortcuts")

    def _shortcut_text(self, en, tw, cn):
        return SHORTCUT_UI.get(self.lang, {}).get(en, self._custom_text(en, tw, cn))

    def _install_shortcut_bindtags(self, widget):
        # 在普通按钮默认 Space 行为之前处理比赛快捷键。
        # 后续新建的模态编辑器不安装此标签，因此正常文字输入不受影响。
        tag = "WhiskerScoreboardShortcut"
        if not hasattr(widget, "bindtags"):
            return
        tags = widget.bindtags()
        if tag not in tags:
            widget.bindtags((tag,) + tags)
        for child in widget.winfo_children():
            self._install_shortcut_bindtags(child)

    def _shortcut_release(self, event):
        pressed = getattr(self, "_shortcut_pressed", None)
        if pressed is not None:
            pressed.discard(getattr(event, "keycode", None) or str(event.keysym).lower())

    def _shortcut_focus_out(self, event=None):
        # 释放事件可能在切换到其他应用时丢失；真正失去应用焦点才清理。
        if self._closing:
            return
        def clear_if_unfocused():
            if self._closing:
                return
            try:
                if self.root.focus_get() is None:
                    self._shortcut_pressed.clear()
            except tk.TclError:
                pass
        self.root.after_idle(clear_if_unfocused)

    def request_score_reset(self):
        if not self._may_operate():
            return
        # 确认前不改变比分。默认焦点放在取消，避免按 Enter 误触。
        self._inline_message(self.tr("reset"),
            self._shortcut_text("Reset both scores to zero?", "確定將雙方比分歸零？", "确定将双方比分归零？"),
            "reset score", self.reset, confirm=True, default_cancel=True)

    def show_shortcuts(self):
        if not self._may_operate():
            return
        store = getattr(self, "shortcut_store", None)
        if store is None:
            self.shortcut_store = store = ShortcutStore()
        draft = dict(store.keys)
        editor, panel, footer, canvas = self._create_inline_panel(
            self._shortcut_title(), "shortcut editor", max_height=720, max_width=760)
        tr = self._shortcut_text
        ttk.Label(panel, text=tr("Click a key to change it. Esc cancels; Delete clears the selected shortcut.",
                                 "點擊按鍵即可變更。Esc 取消擷取；Delete 清除所選快捷鍵。",
                                 "点击按键即可更改。Esc 取消捕获；Delete 清除所选快捷键。"),
                  wraplength=650, justify="left").pack(fill="x", pady=(0, 8))
        ttk.Label(panel, text=self.tr("direction"), wraplength=650).pack(fill="x", pady=(0, 8))
        table = ttk.Frame(panel)
        table.pack(fill="x")
        table.columnconfigure(0, weight=2)
        table.columnconfigure(1, weight=1)
        table.columnconfigure(2, weight=1)
        for col, text in enumerate((tr("Function", "功能", "功能"), tr("Default", "預設", "默认"), tr("Custom", "自訂", "自定义"))):
            ttk.Label(table, text=text, font=(self.family, 11, "bold")).grid(row=0, column=col, sticky="w", padx=4, pady=4)
        focusables, buttons, function_labels = [], {}, {}
        active, selected = [None], [None]
        # 固定在底部，长列表滚动时操作反馈仍可见。
        error = ttk.Label(footer, text=tr("Invalid configuration. Defaults loaded.", "設定檔無效，已載入預設值。", "配置文件无效，已载入默认值。") if store.error else tr("Select a shortcut first.", "請先選擇快捷鍵。", "请先选择快捷键。"),
                          foreground="#9A2B26" if store.error else "#36566F", wraplength=650, justify="left")
        error.pack(fill="x", pady=(0, 4))
        footer.bind("<Configure>", lambda e: error.configure(wraplength=max(80, e.width-8)), add="+")

        def feedback(text, failure=False):
            error.configure(text=text, foreground="#9A2B26" if failure else "#176B46")

        def paint():
            for action, button in buttons.items():
                is_selected = selected[0] == action
                button.configure(text=tr("Press a key…", "請按鍵…", "请按键…") if active[0] == action else shortcut_name(draft[action]))
                label = function_labels[action]
                label.configure(text=("▶ " if is_selected else "") + self._shortcut_action_text(action),
                                foreground="#0759A6" if is_selected else "#20252A",
                                font=(self.family, 10, "bold" if is_selected else "normal"))

        def stop_capture():
            active[0] = None
            self._shortcut_capture = None
            self._shortcut_capture_widget = None
            paint()

        def capture(event):
            action = active[0]
            if action is None or self._inline_editor is not editor:
                return None
            if str(event.keysym).lower() == "escape":
                stop_capture()
                feedback(tr("Capture cancelled.", "已取消擷取。", "已取消捕获。"))
                return "break"
            if event.widget is not buttons[action]:
                return None
            if str(event.keysym).lower() in ("backspace", "delete"):
                clear_selected()
                return "break"
            key = shortcut_event_key(event)
            if key is None or key in LOCKED_SHORTCUTS.values():
                feedback(tr("Reserved key or combination. Use a single supported key.",
                    "保留按鍵或組合鍵。請改用支援的單一按鍵。",
                    "保留按键或组合键。请改用支持的单一按键。"), True)
                return "break"
            conflict = next((a for a,v in draft.items() if a != action and v == key), None)
            if conflict is not None:
                feedback(tr("Key already assigned: ", "按鍵已使用：", "按键已使用：") + self._shortcut_action_text(conflict), True)
                return "break"
            draft[action] = key
            stop_capture()
            feedback(self._shortcut_action_text(action) + " → " + shortcut_name(key) + "  ·  " +
                     tr("Save & Apply", "儲存並套用", "保存并应用"))
            return "break"

        def select(action):
            if self._closing or self._inline_editor is not editor:
                return "break"
            selected[0] = action
            stop_capture()
            feedback(tr("Selected: ", "已選擇：", "已选择：") + self._shortcut_action_text(action))
            return "break"

        def begin(action):
            if self._closing or self._inline_editor is not editor:
                return
            selected[0] = action
            active[0] = action
            self._shortcut_capture = capture
            self._shortcut_capture_widget = buttons[action]
            feedback(self._shortcut_action_text(action) + " · " +
                     tr("Press a key…", "請按鍵…", "请按键…"))
            paint()
            buttons[action].focus_set()

        def restore_defaults():
            if self._closing or self._inline_editor is not editor:
                return
            # 必须先更新草稿再重绘，否则显示的仍是旧键位。
            draft.clear()
            draft.update(SHORTCUT_KEYS)
            selected[0] = None
            stop_capture()
            feedback(tr("Defaults restored. Save & Apply to confirm.", "已恢復預設快捷鍵，請儲存並套用。", "已恢复默认快捷键，请保存并应用。"))

        def clear_selected():
            if self._closing or self._inline_editor is not editor:
                return
            action = selected[0]
            if action is None:
                feedback(tr("Select a shortcut first.", "請先選擇快捷鍵。", "请先选择快捷键。"), True)
                return
            draft[action] = None
            stop_capture()
            feedback(tr("Shortcut cleared: ", "已清除快捷鍵：", "已清除快捷键：") +
                     self._shortcut_action_text(action) + "  ·  " +
                     tr("Save & Apply", "儲存並套用", "保存并应用"))

        for row, action in enumerate(SHORTCUT_KEYS, 1):
            label = ttk.Label(table, text=self._shortcut_action_text(action), wraplength=290)
            label.grid(row=row, column=0, sticky="w", padx=4, pady=3)
            default_label = ttk.Label(table, text=shortcut_name(SHORTCUT_KEYS[action]))
            default_label.grid(row=row, column=1, sticky="w", padx=4)
            if action in LOCKED_SHORTCUTS:
                ttk.Label(table, text="🔒 " + shortcut_name(draft[action]), foreground="#36566F").grid(row=row, column=2, sticky="w", padx=4)
                continue
            button = ttk.Button(table, text=shortcut_name(draft[action]), command=lambda a=action: begin(a))
            button.grid(row=row, column=2, sticky="ew", padx=4, pady=2)
            button.bind("<KeyPress>", capture)
            button.bind("<Return>", lambda e,b=button,a=action: capture(e) if active[0] == a else (b.invoke(), "break")[1])
            buttons[action] = button
            function_labels[action] = label
            # 可以单击功能名称或默认值来选中，不必先进入按键捕获。
            for item in (label, default_label):
                item.configure(cursor="hand2")
                item.bind("<Button-1>", lambda e,a=action: select(a))
            focusables.append(button)

        utility = ttk.Frame(footer)
        utility.pack(fill="x", pady=(0, 4))
        clear = ttk.Button(utility, text=tr("Clear selected shortcut", "清除所選快捷鍵", "清除所选快捷键"), command=clear_selected)
        clear.pack(side="left", expand=True, fill="x", padx=2)
        clear.bind("<Return>", lambda e: (clear.invoke(), "break")[1])
        focusables.append(clear)
        restore = ttk.Button(utility, text=tr("Restore Defaults", "恢復預設", "恢复默认"), command=restore_defaults)
        restore.pack(side="left", expand=True, fill="x", padx=2)
        restore.bind("<Return>", lambda e: (restore.invoke(), "break")[1])
        focusables.append(restore)

        def save():
            if self._inline_editor is not editor:
                return
            stop_capture()
            try:
                store.save(draft)
            except (OSError, ValueError) as exc:
                feedback(tr("Could not save: ", "無法儲存：", "无法保存：") + str(exc), True)
                return
            self.shortcut_label.configure(text=self.shortcut_text())
            self._inline_action(editor)

        controls = (
            (tr("Save & Apply", "儲存並套用", "保存并应用"), save),
            (self.tr("cancel"), lambda: self._inline_action(editor)))
        for text, action in controls:
            b = ttk.Button(footer, text=text, command=action)
            b.pack(side="left", expand=True, fill="x", padx=2)
            b.bind("<Return>", lambda e,b=b: (b.invoke(), "break")[1])
            focusables.append(b)
        self._setup_inline_panel_keys(editor, panel, canvas, focusables)

    def show_help(self):
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            self.tr("instructions"), "instructions", max_height=720, max_width=760)

        # 模仿缩进式文档排版：三项共享一个编号列和一个正文列。
        # 以 Grid 实现 Tab 制表位，而非使用数量不定的空格；正文保留换行。
        body = ttk.Frame(panel)
        body.pack(fill="x", anchor="w", pady=(8, 6))
        body.columnconfigure(0, minsize=36)
        body.columnconfigure(1, weight=1)
        justify = self._language_justify()
        heading_font = (self.family, 12, "bold")
        regular_font = (self.family, 11, "normal")

        def numbered_heading(row, number, text, space_above=0):
            ttk.Label(body, text=number, font=heading_font).grid(
                row=row, column=0, sticky="nw", padx=(0, 10),
                pady=(space_above, 0))
            heading = ttk.Label(body, text=text, font=heading_font,
                                wraplength=662, justify=justify,
                                anchor="e" if justify == "right" else "w")
            heading.grid(row=row, column=1, sticky="ew",
                         pady=(space_above, 0))
            return heading

        # 1. 双屏使用说明：整段加粗，原有两行之间的换行不变；
        # 自动换行也保持悬挂缩进，与第一行正文对齐。
        explanation = numbered_heading(0, "1.", self.tr("help"))

        # 使用说明中的快捷键清单移至专用设置面板；二、三项均是可点击的目录。
        links, notes, statuses = [], [explanation], []
        language_store = getattr(self, "language_packs", None)
        shortcut_store = getattr(self, "shortcut_store", None)
        directories = (
            ("2.", LANGUAGE_FOLDER_LABELS.get(self.lang, LANGUAGE_FOLDER_LABELS["en"]),
             LANGUAGE_FOLDER_DISPLAY, language_store.directory if language_store is not None else language_pack_directory()),
            ("3.", SHORTCUT_FOLDER_LABELS.get(self.lang, SHORTCUT_FOLDER_LABELS["en"]),
             SHORTCUTS_DISPLAY, shortcut_store.directory if shortcut_store is not None else shortcuts_directory()),
        )
        for i, (number, title, path_text, directory) in enumerate(directories):
            row = 1 + 2*i
            note = numbered_heading(row, number, title, 15)
            notes.append(note)
            folder_content = ttk.Frame(body)
            folder_content.grid(row=row+1, column=1, sticky="ew", pady=(4, 0))
            link = ttk.Label(folder_content, text=path_text, foreground="#0759A6",
                             font=(self.family, 11, "underline"), cursor="hand2",
                             takefocus=True, wraplength=662, justify="left", anchor="w")
            link.pack(fill="x", anchor="w")
            status = ttk.Label(folder_content, text="", foreground="#9A2B26",
                               wraplength=662, justify="left", anchor="w")
            links.append(link)
            statuses.append(status)

            def open_folder(event=None, d=directory, message=status):
                if self._closing or self._inline_editor is not editor:
                    return "break"
                try:
                    d.mkdir(parents=True, exist_ok=True)
                    if sys.platform == "win32":
                        os.startfile(str(d))
                    elif sys.platform == "darwin":
                        subprocess.Popen(["open", str(d)])
                    else:
                        subprocess.Popen(["xdg-open", str(d)])
                    message.pack_forget()
                    message.configure(text="")
                except (OSError, RuntimeError) as exc:
                    message.configure(text=self._custom_text(
                        "Could not open the folder: ", "無法開啟資料夾：", "无法打开文件夹：") + str(exc))
                    message.pack(fill="x", pady=(3, 0))
                    lifecycle_log("configuration folder unavailable")
                return "break"

            link.bind("<Button-1>", open_folder)
            link.bind("<Return>", open_folder)
            link.bind("<space>", open_folder)
            link.bind("<FocusIn>", lambda e,l=link: l.configure(background="#D8ECF8"), add="+")
            link.bind("<FocusOut>", lambda e,l=link: l.configure(background=""), add="+")

        last_wrap = None
        def wrap_help(event):
            nonlocal last_wrap
            width = max(1, event.width - 38)
            if width == last_wrap:
                return
            last_wrap = width
            for label in (*notes, *links, *statuses):
                label.configure(wraplength=width)
        body.bind("<Configure>", wrap_help, add="+")
        ok = ttk.Button(footer, text=self.tr("ok"),
                        command=lambda: self._inline_action(editor))
        ok.pack(anchor="e")
        ok.bind("<Return>", lambda e: (ok.invoke(), "break")[1])
        self._setup_inline_panel_keys(editor, panel, canvas, [ok, *links])

    def control_side(self, side):
        """Map referee-screen directions to the shared audience-order model."""
        if self.secondary is not None:
            return "right" if side == "left" else "left"
        return side

    def change(self, side, amount):
        self.model.change(self.control_side(side), amount)
        self.redraw()

    def reset(self):
        self.model.reset()
        self.redraw()

    def swap(self):
        self.model.swap()
        self.redraw()

    def edit_name(self, side, on_saved=None):
        if not self._may_operate():
            return
        # 双屏模式中，裁判端和观众端的左右方向相反。
        model_side = self.control_side(side)
        attr = model_side + "_name"
        color_attr = model_side + "_color"
        image_attr = model_side + "_image"
        window, panel, footer, canvas = self._create_inline_panel(
            self.tr("edit_names"), "team editor", max_height=640, max_width=550)
        ttk.Label(panel, text=self.tr(side + "_name")).pack(anchor="w")
        field = ttk.Entry(panel, width=36)
        field.insert(0, getattr(self.model, attr))
        field.pack(fill="x", pady=(4, 8))

        selected = getattr(self.model, color_attr)
        selected_image = getattr(self.model, image_attr)
        color_row = ttk.Frame(panel)
        color_row.pack(fill="x", pady=(2, 5))

        # 显示当前颜色及相应的黑/白文字，点击按钮打开原生颜色选择器。
        preview = tk.Label(
            color_row, text=selected.upper(), width=13, padx=8, pady=8,
            background=selected, foreground=contrasting_text_color(selected),
            relief="solid", borderwidth=1, font=("Arial", 11, "bold"),
        )
        preview.pack(side="left", fill="x", expand=True, padx=(0, 8))

        def choose_color():
            nonlocal selected, selected_image
            _, chosen = self._native_dialog(colorchooser.askcolor,
                color=selected, parent=self.root, title=self.tr("team_color"))
            if self._closing or not window.winfo_exists():
                return
            if chosen:
                selected = chosen.upper()
                selected_image = None
                update_image_preview()
                preview.configure(
                    text=selected, background=selected,
                    foreground=contrasting_text_color(selected))
            # 取消颜色选择器时，保留先前的选择。

        color_button = ttk.Button(
            color_row, text=self.tr("team_color") + "…", command=choose_color)
        color_button.pack(side="right")

        image_row = ttk.Frame(panel)
        image_row.pack(fill="x")
        image_preview = tk.Label(panel, background="#f4f6f8", borderwidth=0)
        hint = ttk.Label(panel, text=self.tr("image_hint"), wraplength=420, justify="left")
        message = tk.Label(panel, foreground="#B42318", background="#f4f6f8",
                           wraplength=380, justify="left", anchor="w")

        def update_image_preview():
            message.configure(text="")
            message.pack_forget()
            # 预留固定的缩略图区域，避免选图后固定大小的窗口截断按钮。
            if selected_image is None:
                thumb = Image.new("RGB", (216, 180), selected)
            else:
                thumb = fit_panel_image(selected_image, 216, 180, selected)
            image_preview.image = ImageTk.PhotoImage(thumb, master=window)
            image_preview.configure(image=image_preview.image)

        def browse_image():
            nonlocal selected_image
            path = self._native_dialog(filedialog.askopenfilename,
                parent=self.root, title=self.tr("browse_image"),
                filetypes=[
                    ("Image files", "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff"),
                    ("All files", "*.*"),
                ])
            if self._closing or not window.winfo_exists() or not path:
                return
            try:
                candidate = load_panel_image(path)
            except ImageRequirementsError as exc:
                message.configure(text=f"{exc.size[0]} × {exc.size[1]} — {self.tr('image_hint')}")
                message.pack(fill="x", pady=(0, 4))
                return
            except (OSError, ValueError, Image.DecompressionBombError):
                message.configure(text=self.tr("image_error"))
                message.pack(fill="x", pady=(0, 4))
                return
            selected_image = candidate
            update_image_preview()

        def remove_image():
            nonlocal selected_image
            selected_image = None
            update_image_preview()

        browse_button = ttk.Button(image_row, text=self.tr("browse_image"), command=browse_image)
        remove_button = ttk.Button(image_row, text=self.tr("remove_image"), command=remove_image)
        browse_button.pack(side="left")
        remove_button.pack(side="right")
        hint.pack(anchor="w", pady=(4, 5))
        image_preview.pack(pady=(2, 5))
        update_image_preview()

        def save():
            name = field.get().strip()
            if name:
                if name != getattr(self.model, attr):
                    self.names_customized = True
                setattr(self.model, attr, name)
            # 队名留空时保留原队名，仍可独立修改面板颜色。
            setattr(self.model, color_attr, selected)
            setattr(self.model, image_attr, selected_image)
            self.redraw()
            self._close_inline_editor()
            if on_saved is not None and not self._closing:
                on_saved()

        # 底部按钮固定可见，小屏幕上内容区独立滚动。
        buttons = ttk.Frame(footer)
        buttons.pack(anchor="e")
        ok_button = ttk.Button(buttons, text=self.tr("ok"), command=save)
        cancel_button = ttk.Button(buttons, text=self.tr("cancel"), command=self._close_inline_editor)
        ok_button.pack(side="left")
        cancel_button.pack(side="left", padx=(8, 0))

        focusables = [field, color_button, browse_button, remove_button, ok_button, cancel_button]
        self._setup_inline_panel_keys(window, panel, canvas, focusables)
        field.bind("<Return>", lambda e: (save(), "break")[1])
        field.selection_range(0, "end")

    def edit_names(self):
        # 确认左队后才打开右队；取消或关闭则结束此次修改。
        self.edit_name("left", on_saved=lambda: self.edit_name("right"))

    def toggle_clock(self):
        if self._closing:
            return
        self.clock.toggle()
        self.timer_button.configure(text=self.tr("pause" if self.clock.running else "start"))
        self.last_clock_second = self.clock.seconds()
        self.redraw()
        if self.clock.running:
            self._schedule_tick()
        else:
            self._cancel_job("_tick_job")

    def reset_clock(self):
        self._cancel_job("_tick_job")
        self.clock.reset()
        self.last_clock_second = 0
        self.timer_button.configure(text=self.tr("start"))
        self.redraw()

    def tick(self):
        self._tick_job = None
        if self._closing or not self.clock.running:
            return
        current = self.clock.seconds()
        if current != self.last_clock_second:
            self.last_clock_second = current
            self.redraw()
        self._schedule_tick()

    def record_dialog(self):
        """内嵌式本局记录确认，采用回调推进流程，不阻塞主窗口。"""
        if not self._may_operate():
            return
        decisive = self.model.left_score != self.model.right_score
        if decisive:
            winner = (self.model.left_name if self.model.left_score > self.model.right_score
                      else self.model.right_name)
            left, right = self.model.teams(mirrored=self.secondary is not None)
            msg = self.tr("confirm", winner=winner, game=self.model.game,
                          score=f"{left[1]} : {right[1]}")
        else:
            msg = self.tr("tied")
        editor, panel, footer, canvas = self._create_inline_panel(
            self.tr("record"), "record game", max_height=390)
        justify = self._language_justify()
        message = ttk.Label(panel, text=msg, wraplength=500, justify=justify,
                            anchor="e" if justify == "right" else "w")
        message.pack(fill="x", pady=(8, 10))
        message.bind("<Configure>", lambda e: message.configure(wraplength=max(80, e.width - 4)))

        def record():
            if self.model.finish_game():
                self.redraw()

        buttons = ttk.Frame(footer)
        buttons.pack(anchor="center")
        yes = ttk.Button(buttons, text=self.tr("yes"),
                         command=lambda: self._inline_action(editor, record))
        yes.pack(side="left", padx=4)
        if not decisive:
            yes.state(["disabled"])
        no = ttk.Button(buttons, text=self.tr("no"),
                        command=lambda: self._inline_action(editor))
        no.pack(side="left", padx=4)
        ttk.Separator(footer).pack(fill="x", pady=12)
        announce = tk.Button(footer, text=self.tr("announce_final"),
                    command=lambda: self._inline_action(editor, self.announce_final_winner),
                    bg="#17456B", fg="#FFFFFF", activebackground="#245A83",
                    activeforeground="#FFFFFF", relief="flat", pady=9,
                    wraplength=500, font=(self.family, 11, "bold"))
        announce.pack(fill="x")
        focusables = ([yes] if decisive else []) + [no, announce]
        for button in focusables:
            button.bind("<Return>", lambda e, b=button: (b.invoke(), "break")[1])
        self._setup_inline_panel_keys(editor, panel, canvas, focusables)

    def finish_game(self):
        self.record_dialog()

    def announce_final_winner(self):
        """确认并检查总胜局；只有最终确认后才提交未记录本局。"""
        if not self._may_operate():
            return
        left_wins, right_wins = self.model.projected_final_wins()
        pending = self.model.left_score != self.model.right_score
        msg = self.tr("final_confirm")
        if pending:
            msg += "\n\n" + self.tr("final_pending")
        totals = [(self.model.left_name, left_wins), (self.model.right_name, right_wins)]
        if self.secondary is not None:
            totals.reverse()
        msg += "\n\n" + "\n".join(f"{name}: {wins}" for name, wins in totals)

        def finalize():
            if left_wins == right_wins:
                self._inline_message(self.tr("final_result"), self.tr("final_tied"),
                                     "final tied", self.record_dialog,
                                     on_cancel=self.record_dialog)
                return
            if pending:
                self.model.finish_game()
            if self.clock.running:
                self.clock.toggle()
            self._cancel_job("_tick_job")
            self.timer_button.configure(text=self.tr("start"))
            self.redraw()
            self.show_final_result()

        self._inline_message(self.tr("announce_final"), msg, "final confirmation",
                             finalize, on_cancel=self.record_dialog, confirm=True)

    def show_final_result(self):
        """裁判胜利画面直接覆盖主窗；观众胜利画面覆盖已有观众窗。
        全程没有新的独立顶层窗口、任务栏入口或 grab。
        """
        if self._closing or self._result_overlay is not None:
            return
        # 用户可能在最终确认面板开启期间切换了复制/扩展模式。
        try:
            self._refresh_display_topology(reposition=False)
        except (OSError, tk.TclError) as exc:
            lifecycle_log("display refresh before result failed: " + type(exc).__name__)
        model = self.model
        if model.left_games == model.right_games:
            return
        winner_index = 0 if model.left_games > model.right_games else 1
        teams = ((model.left_name, model.left_games, winner_index == 0),
                 (model.right_name, model.right_games, winner_index == 1))
        title = model.title
        self._result_prior_fullscreen = self.fullscreen
        self._result_prior_geometry = self.root.geometry()
        self._result_prior_state = self.root.state()
        self._result_prior_monitors = list(self.monitors)
        canvases = []

        def update_animation(active, elapsed):
            for canvas in canvases:
                if canvas.winfo_exists():
                    self.highlight_winner_card(canvas, active)
                    self.animate_celebration_particles(canvas, elapsed)

        animation = VictoryAnimation(self.root, update_animation)
        self._victory_animation = animation

        def create(parent, is_control):
            overlay = tk.Frame(parent, bg="#0A1526")
            if is_control:
                self._result_overlay = overlay
            else:
                self._result_audience_overlay = overlay
            overlay.place(x=0, y=0, relwidth=1, relheight=1)
            overlay.lift()
            canvas = tk.Canvas(overlay, bg="#0A1526", highlightthickness=0)
            canvases.append(canvas)
            if is_control:
                footer = tk.Frame(overlay, bg="#0A1526", pady=12)
                footer.pack(side="bottom", fill="x")
                close = tk.Button(footer, text=self.tr("close_result") + "  (Esc)",
                    command=self.close_final_result, bg="#D9B75A", fg="#101820",
                    activebackground="#F2D888", activeforeground="#101820",
                    font=(self.family, 12, "bold"), relief="flat", padx=24, pady=7)
                close.pack()
                self._result_focus = close
            canvas.pack(fill="both", expand=True)
            order = teams[::-1] if is_control and self.secondary is not None else teams
            canvas.bind("<Configure>", lambda e: self.draw_final_result(
                canvas, title, order, animation.active, animation.elapsed))
            return canvas

        try:
            create(self.root, True)
            if self.audience_window is not None:
                create(self.audience_window, False)
            self._apply_result_mode()
            # 恢复与最小化只依赖原主窗；观众仍由原双屏同步机制管理。
            self.root.update_idletasks()
            for index, canvas in enumerate(canvases):
                order = teams[::-1] if index == 0 and self.secondary is not None else teams
                self.draw_final_result(canvas, title, order, animation.active, animation.elapsed)
            if self._result_focus is not None:
                self._result_focus.focus_set()
            animation.start()
            lifecycle_log("final result displayed inside existing windows")
        except (OSError, tk.TclError):
            self.close_final_result()
            if not self._closing:
                self._inline_message(self.tr("display_settings"), self.tr("display_error"),
                                     "display error", lambda: None)

    def _apply_result_mode(self):
        """保留主窗口唯一任务栏入口，且允许 Win+D 正常显示桌面。"""
        if self.audience_window is not None:
            if self.audience_window.state() in ("withdrawn", "iconic"):
                self.audience_window.deiconify()
            self.audience_window.update_idletasks()
            position_audience_result_window(self.audience_window, self.secondary)
        position_result_window(self.root, self.primary)
        self.root.lift()
        if self._result_focus is not None:
            self._result_focus.focus_set()
        self._queue_dual_sync(restore=True)

    def close_final_result(self, event=None):
        """退出结果显示，恢复进入前的窗口模式及计分画面。"""
        if self._victory_animation is not None:
            self._victory_animation.cancel()
            self._victory_animation = None
        for attr in ("_result_overlay", "_result_audience_overlay"):
            overlay = getattr(self, attr, None)
            setattr(self, attr, None)
            if overlay is not None and overlay.winfo_exists():
                overlay.destroy()
        self._result_focus = None
        self._cancel_job("_dual_sync_job")
        self._dual_restore_requested = False
        if self._closing:
            return "break"
        fullscreen = self._result_prior_fullscreen
        try:
            changed = self._refresh_display_topology(reposition=False)
            self._apply_display_mode(fullscreen)
            if (not fullscreen and not changed and self.monitors == self._result_prior_monitors
                    and self._result_prior_geometry):
                self.root.geometry(self._result_prior_geometry)
                if self._result_prior_state == "zoomed":
                    self.root.state("zoomed")
            self._queue_dual_sync(restore=True)
        except (OSError, tk.TclError) as exc:
            lifecycle_log("result restore error: " + type(exc).__name__)
        self.board.focus_set()
        self.redraw()
        return "break"

    def highlight_winner_card(self, canvas, active):
        """仅柔和改变获胜方的成绩卡背景和金色边框，保持比分清晰。"""
        canvas.itemconfigure("winner_card", fill="#594727" if active else "#213249",
                             outline="#F3DA96" if active else "#E7C675")
        canvas.itemconfigure("winner_stripe", fill="#F3DA96" if active else "#E7C675")

    def animate_celebration_particles(self, canvas, elapsed):
        """更新已存在的装饰粒子，不重绘文字或成绩。"""
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w < 20 or h < 20:
            return
        for i in range(CELEBRATION_PARTICLE_COUNT):
            points, color = celebration_particle(i, elapsed, w, h)
            tag = f"celebration_particle_{i}"
            canvas.coords(tag, *points)
            canvas.itemconfigure(tag, fill=color)

    def draw_final_result(self, canvas, title, teams, flash_active=False, elapsed=0.0):
        """深蓝金色颁奖画面，随每个荧幕的实际比例自动排版。"""
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w < 20 or h < 20:
            return
        canvas.delete("all")
        bg, gold, pale, muted = "#0A1526", "#E7C675", "#F7F6F1", "#B4C5DB"
        canvas.configure(bg=bg)
        u = min(w, h)
        center = w / 2
        def text(x, y, value, size, width, color=pale, family=None):
            f = self.fit_font(str(value), family or self.family, size, width, bold=True)
            canvas.create_text(x, y, text=str(value), font=f, fill=color)

        # 金色边框与低调庆祝装饰，保持中央文字区域留白。
        margin = u * 0.027
        canvas.create_rectangle(margin, margin, w-margin, h-margin,
                                outline="#5C523C", width=max(1, round(u*.002)))
        for i in range(CELEBRATION_PARTICLE_COUNT):
            points, color = celebration_particle(i, elapsed, w, h)
            canvas.create_polygon(*points, fill=color, outline="",
                                  tags=(f"celebration_particle_{i}",))
        text(center, h*.095, title, h*.045, w*.82, muted)
        # 奖杯用矢量几何绘制，不依赖系统 emoji 字体。
        cy, cup = h*.205, u*.065
        canvas.create_arc(center-cup*1.05, cy-cup*.66, center+cup*1.05,
                          cy+cup*.40, start=0, extent=180, style="arc",
                          outline=gold, width=max(2, round(u*.005)))
        canvas.create_arc(center-cup*1.05, cy-cup*.75, center+cup*1.05,
                          cy+cup*.55, start=180, extent=180, style="arc",
                          outline=gold, width=max(2, round(u*.005)))
        canvas.create_polygon(center-cup*.68, cy-cup*.82, center+cup*.68, cy-cup*.82,
                              center+cup*.46, cy+cup*.20, center+cup*.18, cy+cup*.47,
                              center-cup*.18, cy+cup*.47, center-cup*.46, cy+cup*.20,
                              fill=gold)
        canvas.create_rectangle(center-cup*.11, cy+cup*.38, center+cup*.11, cy+cup*.77,
                                fill=gold, outline="")
        canvas.create_rectangle(center-cup*.48, cy+cup*.76, center+cup*.48, cy+cup*.99,
                                fill=gold, outline="")
        text(center, h*.325, self.tr("champion"), h*.055, w*.80, gold)
        winner = next(team for team in teams if team[2])
        text(center, h*.435, winner[0], h*.10, w*.82, pale)
        text(center, h*.54, self.tr("final_result"), h*.038, w*.75, muted)

        # 累计胜局成绩按各显示端原有队伍顺序呈现。
        card_y0, card_y1 = h*.61, h*.89
        for col, (name, wins, won) in enumerate(teams):
            x0, x1 = (w*.12, w*.46) if col == 0 else (w*.54, w*.88)
            cx = (x0+x1)/2
            canvas.create_rectangle(x0, card_y0, x1, card_y1,
                                    fill="#14263B" if not won else "#213249",
                                    outline=gold if won else "#41566D",
                                    width=max(1, round(u*.003)),
                                    tags=("winner_card",) if won else ("other_card",))
            if won:
                canvas.create_rectangle(x0, card_y0, x1, card_y0+u*.008,
                                        fill=gold, outline="", tags=("winner_stripe",))
            text(cx, h*.66, name, h*.044, (x1-x0)*.88, pale)
            text(cx, h*.755, wins, h*.10, (x1-x0)*.86,
                 gold if won else pale, self.score_family)
            text(cx, h*.84, self.tr("wins"), h*.034, (x1-x0)*.88, muted)
        text(center, h*.75, ":", h*.06, w*.07, gold, self.score_family)
        self.highlight_winner_card(canvas, flash_active)

    def edit_match(self):
        """主窗口内嵌比赛设定；仅按确定后才提交更改。"""
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            self.tr("settings"), "match settings", max_height=520)
        left, right = self.model.teams(mirrored=self.secondary is not None)
        values = [
            (self.tr("match_title"), self.model.title),
            (self.tr("current_game"), str(self.model.game)),
            (f"{left[0]} — {self.tr('wins')} ({self.tr('left_name')})", str(left[2])),
            (f"{right[0]} — {self.tr('wins')} ({self.tr('right_name')})", str(right[2])),
        ]
        fields = []
        for label, value in values:
            # 标签与输入框上下排列，可容纳不同语言、较长队名和小尺寸主窗。
            ttk.Label(panel, text=label, wraplength=500, justify="left").pack(anchor="w", pady=(3, 2))
            field = ttk.Entry(panel, width=36)
            field.insert(0, value)
            field.pack(fill="x", pady=(0, 8))
            fields.append(field)

        error_label = ttk.Label(footer, foreground="#ab2525", wraplength=500, justify="left")
        error_label.pack(fill="x")

        def save():
            if self._closing or self._inline_editor is not editor:
                return
            try:
                title = fields[0].get().strip()
                game, left_wins, right_wins = (int(field.get()) for field in fields[1:])
                if not title or game < 1 or min(left_wins, right_wins) < 0:
                    raise ValueError
            except ValueError:
                error_label.configure(text=self.tr("invalid"))
                return

            def apply_settings():
                self.model.title, self.model.game = title, game
                setattr(self.model, self.control_side("left") + "_games", left_wins)
                setattr(self.model, self.control_side("right") + "_games", right_wins)
                self.redraw()

            self._inline_action(editor, apply_settings)

        buttons = ttk.Frame(footer)
        buttons.pack(anchor="e")
        ok = ttk.Button(buttons, text=self.tr("ok"), command=save)
        ok.pack(side="left")
        cancel = ttk.Button(buttons, text=self.tr("cancel"),
                            command=lambda: self._inline_action(editor))
        cancel.pack(side="left", padx=(8, 0))
        for field in fields:
            field.bind("<Return>", lambda e: (save(), "break")[1])
        ok.bind("<Return>", lambda e: (ok.invoke(), "break")[1])
        cancel.bind("<Return>", lambda e: (cancel.invoke(), "break")[1])
        self._setup_inline_panel_keys(editor, panel, canvas, fields + [ok, cancel])

    def on_double_click(self, event):
        if not self._may_operate():
            return "break"
        # 仅在队名区域执行双击改名。控制端与显示端方向相反。
        h = self.board.winfo_height()
        if 0.18 * h <= event.y <= 0.40 * h:
            is_left = event.x < self.board.winfo_width() / 2
            self.edit_name("left" if is_left else "right")

    def start_displays(self):
        self._startup_job = None
        if self._closing:
            return
        # 启动时仅定位普通窗口，不自动进入全屏。
        try:
            self.set_fullscreen(False)
        except OSError as exc:
            self.notice(self.tr("display_settings"), self.tr("display_error"))
        if not self._closing:
            self._dual_ready = sys.platform == "win32" and self.audience_window is not None
            self.board.focus_force()
            if self._dual_ready:
                self._queue_dual_sync(restore=True)

    def set_fullscreen(self, fullscreen):
        self._refresh_display_topology(reposition=False)
        self._apply_display_mode(fullscreen)

    def _apply_display_mode(self, fullscreen):
        self.fullscreen = fullscreen
        if self.audience_window is not None:
            if self.audience_window.state() in ("withdrawn", "iconic"):
                self.audience_window.deiconify()
            self.audience_window.update_idletasks()
            position_window(self.audience_window, self.secondary, fullscreen)
        position_window(self.root, self.primary, fullscreen)
        self.root.lift()
        target = self._result_focus or self.board
        target.focus_set()
        self.redraw()
        self._queue_dual_sync(restore=True)

    def toggle_fullscreen(self):
        self.set_fullscreen(not self.fullscreen)

    def on_key(self, event):
        if self._closing:
            return "break"
        capture = getattr(self, "_shortcut_capture", None)
        if capture is not None and self._inline_editor is not None:
            if str(event.keysym).lower() == "escape" or event.widget is getattr(self, "_shortcut_capture_widget", None):
                return capture(event)
            if self._is_editor_widget(event.widget):
                return
            self._queue_inline_focus()
            return "break"
        if event.keysym.lower() == "q" and event.state & 0x0004:
            return self.close_app()
        if getattr(self, "_result_overlay", None) is not None:
            if event.keysym.lower() in ("escape", "return"):
                return self.close_final_result(event)
            return "break"
        if self._inline_editor is not None:
            if self._native_dialog_depth:
                return
            key = event.keysym.lower()
            if key == "escape":
                self._cancel_inline_editor()
                return "break"
            if not self._is_editor_widget(event.widget):
                self._queue_inline_focus()
                return "break"
            # Entry 等编辑控件照常接收文字，不触发计分键、全屏等快捷键。
            return
        if self.modal is not None:
            if event.keysym.lower() == "escape" and not self._native_dialog_depth:
                try:
                    command = self.modal.protocol("WM_DELETE_WINDOW")
                    if command:
                        self.root.tk.call(command)
                except tk.TclError:
                    pass
            else:
                self._queue_modal_restore()
            return "break"
        key = shortcut_event_key(event)
        if key is None:
            return
        # 在按键释放之前忽略 Windows 自动重复 KeyPress 事件。
        mapping = self._shortcut_keys()
        action = next((a for a,v in mapping.items() if v == key), None)
        if action is None or (action == "exit_fullscreen" and not self.fullscreen):
            return
        if not self._may_operate():
            return "break"
        pressed = getattr(self, "_shortcut_pressed", None)
        if pressed is None:
            self._shortcut_pressed = pressed = set()
        physical_key = getattr(event, "keycode", None) or key
        if physical_key in pressed:
            return "break"
        pressed.add(physical_key)

        actions = {
            "left_plus": lambda: self.change("left", 1),
            "left_minus": lambda: self.change("left", -1),
            "right_plus": lambda: self.change("right", 1),
            "right_minus": lambda: self.change("right", -1),
            "reset": self.request_score_reset,
            "swap": self.swap,
            "timer_toggle": self.toggle_clock,
            "reset_clock": self.reset_clock,
            "edit_names": self.edit_names,
            "record": self.finish_game,
            "settings": self.edit_match,
            "fullscreen": self.toggle_fullscreen,
            "exit_fullscreen": self.toggle_fullscreen,
        }
        actions[action]()
        return "break"

    def fit_font(self, text, family, size, width, bold=False):
        """用实际文字宽度缩放字号，避免长队名或多位比分被截断。"""
        size = max(10, int(size))
        while size > 10:
            f = tkfont.Font(root=self.root, family=family, size=-size,
                            weight="bold" if bold else "normal")
            if f.measure(str(text)) <= width:
                break
            size = max(10, int(size * 0.9))
        return (family, -size, "bold" if bold else "normal")

    def redraw(self, event=None):
        if self._closing:
            return
        if self.audience_board is not None:
            self.draw_design(self.board, mirrored=True)
            self.draw_design(self.audience_board, mirrored=False)
        else:
            self.draw_design(self.board, mirrored=False, single=True)

    def draw_design(self, c, mirrored=False, single=False):
        """设计 A：大比分、自定义颜色队伍区域、比赛名称、计时和局数。"""
        w, h = c.winfo_width(), c.winfo_height()
        if w < 20 or h < 20:
            return
        c.delete("all")
        c.configure(bg="#101820")
        margin = max(6, min(w, h) * 0.023)
        gap = margin
        half = w / 2
        cache = getattr(c, "_panel_image_cache", None)
        if cache is None:
            cache = c._panel_image_cache = {}
        used = set()

        def panel_background(slot, x0, y0, x1, y1, color, image):
            c.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
            if image is None:
                return
            used.add(slot)
            left, top = round(x0), round(y0)
            iw = max(1, round(x1) - left)
            ih = max(1, round(y1) - top)
            cached = cache.get(slot)
            if cached is None or cached[0] is not image or cached[1:4] != (iw, ih, color):
                pixels = fit_panel_image(image, iw, ih, color)
                photo = ImageTk.PhotoImage(pixels, master=c)
                cached = cache[slot] = (image, iw, ih, color, photo)
            c.create_image(left, top, anchor="nw", image=cached[4])

        def text(x, y, value, size, width, color="#FFFFFF", family=None, bold=True, outline=False):
            f = self.fit_font(str(value), family or self.family, size, width, bold=bold)
            # 图片明暗可能不均匀，使用白字加黑色描边。
            if outline:
                offset = max(1, min(4, round(abs(f[1]) * 0.025)))
                for dx, dy in ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)):
                    c.create_text(x + dx * offset, y + dy * offset, text=str(value), font=f, fill="#000000")
            c.create_text(x, y, text=str(value), font=f, fill=color)

        # 赛事名称及共用比赛时间。
        text(half, h * 0.045, self.model.title, h * 0.052, w - 4 * margin, "#D7E1EA")
        text(half, h * 0.125, self.clock.text(), h * 0.084, w - 4 * margin,
             "#FFFFFF", self.score_family)

        teams = self.model.teams(mirrored)
        images = self.model.team_images(mirrored)
        top, bottom = h * 0.19, h * (0.79 if single else 0.90)
        panel_height = bottom - top
        for col, (name, score, games, color) in enumerate(teams):
            x0 = col * half + margin
            x1 = (col + 1) * half - margin
            cx = (x0 + x1) / 2
            image = images[col]
            panel_background(("main", col), x0, top, x1, bottom, color, image)
            foreground = "#FFFFFF" if image is not None else contrasting_text_color(color)
            text(cx, top + panel_height * 0.13, name,
                 min(panel_height * 0.13, half * 0.11), x1 - x0 - 2 * margin,
                 foreground, outline=image is not None)
            text(cx, top + panel_height * 0.52, score,
                 min(panel_height * 0.63, half * 0.75), x1 - x0 - 2 * margin,
                 foreground, family=self.score_family, outline=image is not None)
            text(cx, top + panel_height * 0.88, f"{self.tr('wins')}: {games}",
                 panel_height * 0.085, x1 - x0 - 2 * margin, foreground, outline=image is not None)
        text(half, h * (0.82 if single else 0.95), self.tr("game", game=self.model.game),
             h * 0.052, w - 4 * margin, "#D7E1EA")

        # 仅一个荧幕时，底部仍显示反向的小比分供测试。
        if single:
            mini_images = self.model.team_images(True)
            for col, (name, score, games, color) in enumerate(self.model.teams(True)):
                x0, x1 = col * half + margin, (col + 1) * half - margin
                image = mini_images[col]
                panel_background(("mini", col), x0, h * 0.87, x1, h - margin / 2, color, image)
                text((x0 + x1) / 2, h * 0.93, f"{name}  {score}  ({self.tr('wins')} {games})",
                     h * 0.045, x1 - x0 - margin,
                     "#FFFFFF" if image is not None else contrasting_text_color(color),
                     outline=image is not None)

        for slot in list(cache):
            if slot not in used:
                del cache[slot]



def main():
    instance = None
    root = None
    app = None
    try:
        instance = WindowsSingleInstance()
        if not instance.primary:
            return 0
        enable_dpi_awareness()
        root = tk.Tk()
        app = ScoreboardApp(root, standalone=True, instance=instance)
        lifecycle_log("application v2.4.1 started")
        root.mainloop()
        return 0
    except Exception as exc:
        locations = " > ".join(f"{f.name}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__))
        lifecycle_log("application error: " + type(exc).__name__ + " at " + locations)
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.MessageBoxW(None,
                    "Unable to start or run the application. Please check the shutdown.log file.",
                    "Whisker Photo Scoreboard v2.4.1", 0x10)
            except Exception:
                pass
        return 1
    finally:
        if app is not None and not app._closing:
            app.close_app()
        elif app is None and root is not None:
            try:
                root.destroy()
            except tk.TclError:
                pass
        if instance is not None:
            instance.close()
        lifecycle_log("application process leaving")


if __name__ == "__main__":
    sys.exit(main())
