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
import os
import threading
import traceback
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


LANGUAGE_NAMES = {'zh-TW': '正體中文',
 'zh-CN': '简体中文',
 'en': 'English',
 'de': 'Deutsch',
 'ms': 'Bahasa Melayu',
 'id': 'Bahasa Indonesia',
 'ja': '日本語',
 'ko': '한국어',
 'fr': 'Français',
 'ru': 'Русский',
 'es': 'Español',
 'pt': 'Português',
 'fil': 'Filipino',
 'vi': 'Tiếng Việt',
 'th': 'ไทย',
 'my': 'မြန်မာ',
 'km': 'ខ្មែរ',
 'lo': 'ລາວ',
 'ar': 'العربية',
 'hi': 'हिन्दी',
 'bn': 'বাংলা',
 'ur': 'اردو',
 'nl': 'Nederlands',
 'sv': 'Svenska',
 'nb': 'Norsk bokmål',
 'da': 'Dansk',
 'fi': 'Suomi',
 'is': 'Íslenska',
 'it': 'Italiano',
 'el': 'Ελληνικά',
 'sr': 'Српски',
 'hr': 'Hrvatski',
 'ca': 'Català',
 'sq': 'Shqip',
 'sl': 'Slovenščina',
 'mk': 'Македонски',
 'tr': 'Türkçe',
 'fa': 'فارسی',
 'uz': 'Oʻzbek tili',
 'ps': 'پښتو',
 'kk': 'Қазақ тілі',
 'mn': 'Монгол хэл',
 'az': 'Azərbaycanca',
 'ku': 'Kurdî (Kurmancî)',
 'prs': 'دری',
 'ky': 'Кыргызча',
 'tg': 'Тоҷикӣ',
 'tk': 'Türkmen dili',
 'pt-BR': 'Português (Brasil)',
 'qu': 'Runasimi (Qullaw)',
 'gn': "Avañe'ẽ",
 'ay': 'Aymar aru',
 'sw': 'Kiswahili',
 'ha': 'Hausa',
 'am': 'አማርኛ',
 'yo': 'Yorùbá',
 'af': 'Afrikaans',
 'zu': 'isiZulu',
 'so': 'Soomaali',
 'ig': 'Igbo'}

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
        'confirm': 'Record {winner} as the winner of game {game}? Scores: {score}. The winner gains one game, scores reset and '
                   'the next game begins.',
        'invalid': 'Enter a title, a positive game number and non-negative win counts.',
        'display_settings': 'Display Settings',
        'display_error': 'Check Windows display settings.',
        'direction': 'Left/right refer to the referee control screen.',
        'single': 'Single-screen mode',
        'help': 'Connect a laptop to an external monitor or TV and select Extend in Windows display settings. The referee and '
                'audience see reversed scores synchronized in real time.',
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
           'confirm': '確認第 {game} 局由 {winner} 獲勝？比分：{score}。確認後增加勝方勝局數、比分歸零並進入下一局。',
           'invalid': '請輸入比賽名稱、正整數局數及非負整數勝局數。',
           'display_settings': '顯示設定',
           'display_error': '請檢查 Windows 顯示設定。',
           'direction': '左右以裁判操作端為準。',
           'single': '單螢幕模式',
           'help': '請使用筆記型電腦，外接螢幕或電視機，並在 Windows 中選擇延伸顯示。裁判端和觀眾端比分反向排列，並即時同步。',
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
           'confirm': '确认第 {game} 局由 {winner} 获胜？比分：{score}。确认后增加胜方赢局数、比分归零并进入下一局。',
           'invalid': '请输入比赛名称、正整数局数及非负整数赢局数。',
           'display_settings': '显示设置',
           'display_error': '请检查 Windows 显示设置。',
           'direction': '左右以裁判操作端为准。',
           'single': '单荧幕模式',
           'help': '请使用手提电脑，外接荧幕或电视机，并在 Windows 中选择扩展显示。裁判端和观众端比分反向排列，并即时同步。',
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
        'confirm': 'Sahkan {winner} menang set {game}? Skor: {score}. Tambah satu kemenangan, kosongkan skor dan mulakan set '
                   'berikutnya.',
        'invalid': 'Masukkan nama, nombor set positif dan bilangan kemenangan bukan negatif.',
        'display_settings': 'Tetapan Paparan',
        'display_error': 'Semak tetapan paparan Windows.',
        'direction': 'Kiri/kanan berdasarkan skrin kawalan pengadil.',
        'single': 'Mod satu skrin',
        'help': 'Sambungkan komputer riba ke monitor atau TV dan pilih Extend dalam tetapan paparan Windows. Skor pengadil dan '
                'penonton dipaparkan terbalik dan disegerakkan serta-merta.',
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
        'confirm': 'Tetapkan {winner} sebagai pemenang gim {game}? Skor: {score}. Tambah kemenangan, reset skor, dan mulai gim '
                   'berikutnya.',
        'invalid': 'Masukkan nama, nomor gim positif, dan jumlah kemenangan tidak negatif.',
        'display_settings': 'Pengaturan Tampilan',
        'display_error': 'Periksa pengaturan tampilan Windows.',
        'direction': 'Kiri/kanan berdasarkan layar kontrol wasit.',
        'single': 'Mode satu layar',
        'help': 'Hubungkan laptop ke monitor atau TV dan pilih Extend pada Windows. Skor kedua layar ditampilkan terbalik dan '
                'tersinkronisasi secara langsung.',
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
        'confirm': 'Valider {winner} comme vainqueur de la manche {game} ? Score : {score}. La victoire est ajoutée, le score '
                   'remis à zéro et la manche suivante débute.',
        'invalid': 'Saisissez un titre, un numéro de manche positif et des victoires non négatives.',
        'display_settings': 'Paramètres d’affichage',
        'display_error': 'Vérifiez les paramètres d’affichage Windows.',
        'direction': 'Gauche/droite selon l’écran de contrôle de l’arbitre.',
        'single': 'Mode écran unique',
        'help': 'Reliez un ordinateur portable à un écran ou téléviseur et choisissez Étendre dans Windows. Les scores sont '
                'inversés entre les deux écrans et synchronisés en temps réel.',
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
        'confirm': '¿Registrar a {winner} como ganador del juego {game}? Marcador: {score}. Se suma una victoria, se reinicia el '
                   'marcador y comienza el siguiente juego.',
        'invalid': 'Introduzca un título, un número de juego positivo y victorias no negativas.',
        'display_settings': 'Ajustes de pantalla',
        'display_error': 'Revise los ajustes de pantalla de Windows.',
        'direction': 'Izquierda/derecha según la pantalla de control del árbitro.',
        'single': 'Modo de una pantalla',
        'help': 'Conecte un portátil a un monitor o televisor y seleccione Extender en Windows. Los marcadores se muestran '
                'invertidos y se sincronizan en tiempo real.',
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
        'confirm': 'Registrar {winner} como vencedor do jogo {game}? Placar: {score}. Soma uma vitória, zera o placar e inicia o '
                   'próximo jogo.',
        'invalid': 'Informe um título, número de jogo positivo e vitórias não negativas.',
        'display_settings': 'Configurações de tela',
        'display_error': 'Verifique as configurações de tela do Windows.',
        'direction': 'Esquerda/direita conforme a tela de controle do árbitro.',
        'single': 'Modo de tela única',
        'help': 'Conecte um notebook a um monitor ou TV e selecione Estender no Windows. Os placares aparecem invertidos e são '
                'sincronizados em tempo real.',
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
         'confirm': 'Itala si {winner} bilang nanalo sa laro {game}? Iskor: {score}. Magdagdag ng panalo, i-reset ang iskor at '
                    'simulan ang susunod na laro.',
         'invalid': 'Maglagay ng pamagat, positibong numero ng laro at di-negatibong bilang ng panalo.',
         'display_settings': 'Mga Setting ng Display',
         'display_error': 'Suriin ang display settings ng Windows.',
         'direction': 'Kaliwa/kanan ayon sa control screen ng referee.',
         'single': 'Isang screen',
         'help': 'Ikonekta ang laptop sa monitor o TV at piliin ang Extend sa Windows. Magkabaligtad ang mga iskor sa dalawang '
                 'screen at sabay na naa-update.',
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
        'confirm': 'Xác nhận {winner} thắng ván {game}? Điểm: {score}. Tăng số ván thắng, đặt lại điểm và sang ván tiếp theo.',
        'invalid': 'Nhập tên, số ván nguyên dương và số ván thắng không âm.',
        'display_settings': 'Cài đặt hiển thị',
        'display_error': 'Kiểm tra cài đặt hiển thị Windows.',
        'direction': 'Trái/phải theo màn hình điều khiển trọng tài.',
        'single': 'Chế độ một màn hình',
        'help': 'Kết nối máy tính xách tay với màn hình hoặc TV rồi chọn mở rộng màn hình trong Windows. Điểm hai màn hình đảo '
                'bên và đồng bộ tức thì.',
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
        'confirm': 'ยืนยันให้ {winner} ชนะเกมที่ {game} หรือไม่? คะแนน: {score} เพิ่มชัยชนะ ล้างคะแนน และเริ่มเกมถัดไป',
        'invalid': 'กรอกชื่อ เกมเป็นจำนวนเต็มบวก และจำนวนเกมที่ชนะไม่ติดลบ',
        'display_settings': 'ตั้งค่าจอภาพ',
        'display_error': 'ตรวจสอบการตั้งค่าจอภาพ Windows',
        'direction': 'ซ้ายและขวาอ้างอิงจากหน้าควบคุมกรรมการ',
        'single': 'โหมดจอเดียว',
        'help': 'เชื่อมต่อแล็ปท็อปกับจอภาพหรือทีวีแล้วเลือกขยายจอใน Windows คะแนนสองจอจะสลับด้านและซิงค์ทันที',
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
        'confirm': 'ပွဲ {game} တွင် {winner} အနိုင်ရကြောင်း အတည်ပြုမလား။ ရမှတ် {score}။ အနိုင်ပွဲတိုး၍ ရမှတ်ပြန်စပြီး '
                   'နောက်ပွဲစပါမည်။',
        'invalid': 'အမည်၊ အပေါင်းကိန်း ပွဲနံပါတ်နှင့် အနုတ်မဟုတ်သော အနိုင်ပွဲအရေအတွက် ထည့်ပါ။',
        'display_settings': 'မျက်နှာပြင် ဆက်တင်',
        'display_error': 'Windows မျက်နှာပြင် ဆက်တင်ကို စစ်ဆေးပါ။',
        'direction': 'ဘယ်/ညာသည် ဒိုင်လူကြီး ထိန်းချုပ်မျက်နှာပြင်အတိုင်း ဖြစ်သည်။',
        'single': 'မျက်နှာပြင်တစ်ခု',
        'help': 'လက်ပ်တော့ကို မော်နီတာ သို့မဟုတ် တီဗီနှင့် ချိတ်ဆက်ပြီး Windows တွင် Extend ကို ရွေးပါ။ မျက်နှာပြင်နှစ်ခု၏ '
                'ရမှတ်များ ဆန့်ကျင်ဘက် အစီအစဉ်ဖြင့် တစ်ပြိုင်နက် ပြောင်းလဲပါမည်။',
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
        'confirm': 'បញ្ជាក់ថា {winner} ឈ្នះវគ្គ {game} ឬ? ពិន្ទុ៖ {score}។ បន្ថែមវគ្គឈ្នះ កំណត់ពិន្ទុសូន្យ '
                   'និងចាប់ផ្ដើមវគ្គបន្ទាប់។',
        'invalid': 'បញ្ចូលឈ្មោះ លេខវគ្គវិជ្ជមាន និងចំនួនវគ្គឈ្នះមិនអវិជ្ជមាន។',
        'display_settings': 'ការកំណត់អេក្រង់',
        'display_error': 'សូមពិនិត្យការកំណត់អេក្រង់ Windows។',
        'direction': 'ឆ្វេង/ស្ដាំ សំដៅលើអេក្រង់គ្រប់គ្រងអាជ្ញាកណ្ដាល។',
        'single': 'របៀបអេក្រង់តែមួយ',
        'help': 'ភ្ជាប់កុំព្យូទ័រយួរដៃទៅអេក្រង់ ឬទូរទស្សន៍ ហើយជ្រើស Extend ក្នុង Windows។ ពិន្ទុនៅអេក្រង់ទាំងពីរប្ដូរខាង '
                'និងធ្វើបច្ចុប្បន្នភាពភ្លាមៗ។',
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
        'confirm': 'ຢືນຢັນໃຫ້ {winner} ຊະນະເກມ {game} ບໍ? ຄະແນນ {score}. ເພີ່ມໄຊຊະນະ ລ້າງຄະແນນ ແລະເລີ່ມເກມຖັດໄປ.',
        'invalid': 'ປ້ອນຊື່ ເລກເກມທີ່ເປັນບວກ ແລະຈຳນວນເກມຊະນະທີ່ບໍ່ຕິດລົບ.',
        'display_settings': 'ຕັ້ງຄ່າຈໍ',
        'display_error': 'ກວດສອບການຕັ້ງຄ່າຈໍ Windows.',
        'direction': 'ຊ້າຍ/ຂວາອີງຕາມຈໍຄວບຄຸມກຳມະການ.',
        'single': 'ໂໝດຈໍດຽວ',
        'help': 'ເຊື່ອມໂນ້ດບຸກກັບຈໍ ຫຼື ໂທລະທັດ ແລະເລືອກ Extend ໃນ Windows. ຄະແນນສອງຈໍສະຫຼັບດ້ານແລະອັບເດດພ້ອມກັນ.',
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
        'confirm': 'هل تسجل {winner} فائزًا بالجولة {game}؟ النتيجة: {score}. يضاف فوز وتُصفّر النقاط وتبدأ الجولة التالية.',
        'invalid': 'أدخل الاسم ورقم جولة موجبًا وعدد انتصارات غير سالب.',
        'display_settings': 'إعدادات العرض',
        'display_error': 'تحقق من إعدادات العرض في Windows.',
        'direction': 'اليسار واليمين حسب شاشة تحكم الحكم.',
        'single': 'وضع شاشة واحدة',
        'help': 'صل الحاسوب المحمول بشاشة أو تلفاز واختر توسيع العرض في Windows. تظهر النتائج بترتيب معكوس على الشاشتين وتتزامن '
                'فورًا.',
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
        'confirm': 'गेम {game} का विजेता {winner} है? स्कोर: {score}। जीत जोड़ें, स्कोर रीसेट करें और अगला गेम शुरू करें।',
        'invalid': 'नाम, धनात्मक गेम संख्या और गैर-ऋणात्मक जीत संख्या दर्ज करें।',
        'display_settings': 'डिस्प्ले सेटिंग',
        'display_error': 'Windows की डिस्प्ले सेटिंग जाँचें।',
        'direction': 'बायाँ/दायाँ रेफरी की नियंत्रण स्क्रीन के अनुसार है।',
        'single': 'एक स्क्रीन मोड',
        'help': 'लैपटॉप को मॉनिटर या टीवी से जोड़ें और Windows में Extend चुनें। दोनों स्क्रीन पर स्कोर उलटे क्रम में और तुरंत '
                'सिंक होते हैं।',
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
        'confirm': 'গেম {game} এ {winner} কে বিজয়ী হিসেবে রেকর্ড করবেন? স্কোর: {score}। জয় যোগ করে স্কোর রিসেট ও পরের গেম শুরু '
                   'হবে।',
        'invalid': 'নাম, ধনাত্মক গেম সংখ্যা এবং অঋণাত্মক জয়ের সংখ্যা লিখুন।',
        'display_settings': 'ডিসপ্লে সেটিংস',
        'display_error': 'Windows ডিসপ্লে সেটিংস পরীক্ষা করুন।',
        'direction': 'বাম/ডান রেফারির নিয়ন্ত্রণ স্ক্রিন অনুযায়ী।',
        'single': 'এক স্ক্রিন মোড',
        'help': 'ল্যাপটপের সঙ্গে মনিটর বা টিভি সংযোগ করে Windows-এ Extend নির্বাচন করুন। দুই স্ক্রিনে স্কোর বিপরীত ক্রমে দেখায় '
                'এবং সঙ্গে সঙ্গে সিঙ্ক হয়।',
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
        'confirm': 'کیا گیم {game} میں {winner} کو فاتح درج کریں؟ اسکور: {score}۔ ایک جیت شامل کرکے اسکور صفر ہوگا اور اگلی گیم '
                   'شروع ہوگی۔',
        'invalid': 'نام، مثبت گیم نمبر اور غیر منفی جیت کی تعداد درج کریں۔',
        'display_settings': 'ڈسپلے کی ترتیبات',
        'display_error': 'Windows کی ڈسپلے ترتیبات چیک کریں۔',
        'direction': 'بائیں اور دائیں ریفری کی کنٹرول اسکرین کے مطابق ہیں۔',
        'single': 'ایک اسکرین موڈ',
        'help': 'لیپ ٹاپ کو مانیٹر یا ٹی وی سے جوڑیں اور Windows میں Extend منتخب کریں۔ دونوں اسکرینوں پر اسکور الٹی ترتیب میں '
                'اور فوری مطابقت کے ساتھ دکھائی دیتے ہیں۔',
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
        'confirm': '{winner} als Sieger von Satz {game} erfassen? Punktestand: {score}. Der Sieger erhält einen Satzgewinn, '
                   'die Punkte werden zurückgesetzt und der nächste Satz beginnt.',
        'invalid': 'Geben Sie einen Wettbewerbsnamen, eine positive Satznummer und nichtnegative Anzahlen gewonnener Sätze '
                   'ein.',
        'display_settings': 'Anzeigeeinstellungen',
        'display_error': 'Überprüfen Sie die Windows-Anzeigeeinstellungen.',
        'direction': 'Links und rechts beziehen sich auf die Schiedsrichteranzeige.',
        'single': 'Einzelbildschirmmodus',
        'help': 'Verbinden Sie einen Laptop mit einem externen Monitor oder Fernseher und wählen Sie in den '
                'Windows-Anzeigeeinstellungen „Erweitern“. Schiedsrichter und Zuschauer sehen die Punktestände in '
                'umgekehrter Reihenfolge und in Echtzeit synchronisiert.',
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
        'confirm': '第 {game} セットの勝者を {winner} として記録しますか？ 得点：{score}。勝者の勝利セット数を1増やし、得点をリセットして次のセットを開始します。',
        'invalid': '大会名、正の整数のセット番号、0以上の整数の勝利セット数を入力してください。',
        'display_settings': '画面設定',
        'display_error': 'Windows のディスプレイ設定を確認してください。',
        'direction': '左右は審判操作画面を基準とします。',
        'single': '単一画面モード',
        'help': 'ノートパソコンを外部モニターまたはテレビに接続し、Windows のディスプレイ設定で「拡張」を選択してください。審判側と観客側では得点の左右が反転し、リアルタイムで同期されます。',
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
        'confirm': '{winner} 팀을 제 {game} 세트의 승자로 기록하시겠습니까? 점수: {score}. 승리 팀의 승리 세트 수가 1 증가하고 점수가 초기화되며 다음 세트가 시작됩니다.',
        'invalid': '대회명, 양의 정수인 세트 번호, 0 이상의 정수인 승리 세트 수를 입력하세요.',
        'display_settings': '디스플레이 설정',
        'display_error': 'Windows 디스플레이 설정을 확인하세요.',
        'direction': '좌우는 심판 조작 화면을 기준으로 합니다.',
        'single': '단일 화면 모드',
        'help': '노트북을 외부 모니터 또는 TV에 연결하고 Windows 디스플레이 설정에서 ‘확장’을 선택하세요. 심판과 관중 화면은 점수가 좌우 반대로 표시되며 실시간으로 동기화됩니다.',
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
        'confirm': 'Записать {winner} как победителя партии {game}? Счёт: {score}. Победителю будет засчитана одна партия, '
                   'счёт обнулится и начнётся следующая партия.',
        'invalid': 'Введите название соревнования, положительный целый номер партии и неотрицательное целое количество '
                   'выигранных партий.',
        'display_settings': 'Настройки экрана',
        'display_error': 'Проверьте настройки дисплея Windows.',
        'direction': 'Левая и правая стороны определяются по экрану судьи.',
        'single': 'Режим одного экрана',
        'help': 'Подключите ноутбук к внешнему монитору или телевизору и выберите «Расширить» в настройках дисплея Windows. '
                'На экранах судьи и зрителей счёт отображается в обратном порядке и синхронизируется в реальном времени.',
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
        'confirm': '{winner} als winnaar van set {game} registreren? Stand: {score}. De winnaar krijgt één set, de score '
                   'wordt gewist en de volgende set begint.',
        'invalid': 'Voer een wedstrijdnaam, positief setnummer en niet-negatieve gehele winsttotalen in.',
        'display_settings': 'Beeldscherminstellingen',
        'display_error': 'Controleer de Windows-beeldscherminstellingen.',
        'direction': 'Links en rechts gelden voor het scheidsrechtersscherm.',
        'single': 'Modus met één scherm',
        'help': 'Sluit een externe monitor of tv aan op de laptop en kies Uitbreiden in Windows. De scores van '
                'scheidsrechter en publiek staan omgekeerd en worden direct gesynchroniseerd.',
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
        'confirm': 'Registrera {winner} som vinnare av set {game}? Poäng: {score}. Vinnaren får ett set, poängen nollställs '
                   'och nästa set börjar.',
        'invalid': 'Ange matchnamn, positivt setnummer och icke-negativa heltal för vunna set.',
        'display_settings': 'Bildskärmsinställningar',
        'display_error': 'Kontrollera bildskärmsinställningarna i Windows.',
        'direction': 'Vänster och höger utgår från domarens skärm.',
        'single': 'Enskärmsläge',
        'help': 'Anslut en bärbar dator till en extern bildskärm eller TV och välj Utöka i Windows. Poängen visas omvänt '
                'för domaren och publiken och synkroniseras direkt.',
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
        'confirm': 'Registrere {winner} som vinner av sett {game}? Poeng: {score}. Vinneren får ett sett, poengene '
                   'nullstilles og neste sett begynner.',
        'invalid': 'Angi kampnavn, positivt settnummer og ikke-negative heltall for vunne sett.',
        'display_settings': 'Skjerminnstillinger',
        'display_error': 'Kontroller skjerminnstillingene i Windows.',
        'direction': 'Venstre og høyre gjelder dommerskjermen.',
        'single': 'Enskjermmodus',
        'help': 'Koble en bærbar PC til en ekstern skjerm eller TV, og velg Utvid i Windows. Dommeren og publikum ser '
                'poengene i omvendt rekkefølge synkronisert i sanntid.',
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
        'confirm': 'Registrer {winner} som vinder af sæt {game}? Point: {score}. Vinderen får ét sæt, point nulstilles, og '
                   'næste sæt begynder.',
        'invalid': 'Indtast kampnavn, positivt sætnummer og ikke-negative heltal for vundne sæt.',
        'display_settings': 'Skærmindstillinger',
        'display_error': 'Kontrollér skærmindstillingerne i Windows.',
        'direction': 'Venstre og højre gælder dommerskærmen.',
        'single': 'Enkelt skærm',
        'help': 'Tilslut en bærbar computer til en ekstern skærm eller et TV, og vælg Udvid i Windows. Dommerens og '
                'publikums point vises omvendt og synkroniseres i realtid.',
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
        'confirm': 'Kirjataanko {winner} erän {game} voittajaksi? Pisteet: {score}. Voittajalle kirjataan yksi erävoitto, '
                   'pisteet nollataan ja seuraava erä alkaa.',
        'invalid': 'Anna ottelun nimi, positiivinen eränumero ja ei-negatiiviset kokonaisluvut erävoitoille.',
        'display_settings': 'Näyttöasetukset',
        'display_error': 'Tarkista Windowsin näyttöasetukset.',
        'direction': 'Vasen ja oikea määräytyvät tuomarin näytön mukaan.',
        'single': 'Yhden näytön tila',
        'help': 'Liitä kannettava ulkoiseen näyttöön tai televisioon ja valitse Windowsissa Laajenna. Tuomarin ja yleisön '
                'pisteet näkyvät käänteisessä järjestyksessä ja päivittyvät reaaliajassa.',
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
        'confirm': 'Skrá {winner} sem sigurvegara lotu {game}? Stig: {score}. Sigurvegarinn fær eina lotu, stigin eru '
                   'núllstillt og næsta lota hefst.',
        'invalid': 'Sláðu inn heiti leiks, jákvæða lotutölu og óneikvæðar heiltölur fyrir unnar lotur.',
        'display_settings': 'Skjástillingar',
        'display_error': 'Athugaðu skjástillingar Windows.',
        'direction': 'Vinstri og hægri miðast við skjá dómara.',
        'single': 'Einn skjár',
        'help': 'Tengdu fartölvu við ytri skjá eða sjónvarp og veldu Extend í Windows. Skor dómara og áhorfenda birtast í '
                'öfugri röð og samstillast í rauntíma.',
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
        'confirm': 'Registrare {winner} come vincitore del set {game}? Punteggio: {score}. Il vincitore ottiene un set, il '
                   'punteggio si azzera e inizia il prossimo set.',
        'invalid': 'Inserisci il titolo, un numero di set positivo e numeri interi non negativi per i set vinti.',
        'display_settings': 'Impostazioni schermo',
        'display_error': 'Controlla le impostazioni dello schermo di Windows.',
        'direction': "Sinistra e destra si riferiscono allo schermo dell'arbitro.",
        'single': 'Modalità schermo singolo',
        'help': 'Collega un portatile a un monitor esterno o TV e seleziona Estendi nelle impostazioni di Windows. I '
                "punteggi dell'arbitro e del pubblico sono invertiti e sincronizzati in tempo reale.",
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
        'confirm': 'Να καταγραφεί η ομάδα {winner} ως νικήτρια του σετ {game}; Σκορ: {score}. Προστίθεται ένα κερδισμένο '
                   'σετ, το σκορ μηδενίζεται και αρχίζει το επόμενο σετ.',
        'invalid': 'Εισαγάγετε τίτλο, θετικό αριθμό σετ και μη αρνητικούς ακέραιους για τα κερδισμένα σετ.',
        'display_settings': 'Ρυθμίσεις οθόνης',
        'display_error': 'Ελέγξτε τις ρυθμίσεις οθόνης των Windows.',
        'direction': 'Αριστερά και δεξιά αναφέρονται στην οθόνη διαιτητή.',
        'single': 'Λειτουργία μίας οθόνης',
        'help': 'Συνδέστε τον φορητό υπολογιστή σε εξωτερική οθόνη ή τηλεόραση και επιλέξτε Επέκταση στα Windows. Τα σκορ '
                'διαιτητή και θεατών εμφανίζονται αντίστροφα και συγχρονίζονται σε πραγματικό χρόνο.',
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
        'confirm': 'Уписати {winner} као победника сета {game}? Резултат: {score}. Победнику се додаје сет, поени се '
                   'поништавају и почиње следећи сет.',
        'invalid': 'Унесите назив меча, позитиван број сета и ненегативне целе бројеве освојених сетова.',
        'display_settings': 'Подешавања екрана',
        'display_error': 'Проверите подешавања екрана у Windows-у.',
        'direction': 'Лево и десно се односе на екран судије.',
        'single': 'Један екран',
        'help': 'Повежите лаптоп са спољним монитором или телевизором и изаберите Extend у Windows-у. Резултати на екранима '
                'судије и публике су обрнути и синхронизовани у реалном времену.',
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
        'confirm': 'Zabilježiti {winner} kao pobjednika seta {game}? Rezultat: {score}. Pobjedniku se dodaje set, bodovi se '
                   'poništavaju i počinje sljedeći set.',
        'invalid': 'Unesite naziv utakmice, pozitivan broj seta i nenegativne cijele brojeve osvojenih setova.',
        'display_settings': 'Postavke zaslona',
        'display_error': 'Provjerite postavke zaslona u sustavu Windows.',
        'direction': 'Lijevo i desno odnose se na zaslon suca.',
        'single': 'Jedan zaslon',
        'help': 'Priključite prijenosno računalo na vanjski monitor ili TV i odaberite Proširi u sustavu Windows. Rezultati '
                'suca i publike prikazuju se obrnuto i sinkroniziraju odmah.',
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
        'confirm': "Registrar {winner} com a guanyador del set {game}? Marcador: {score}. S'afegeix un set al guanyador, es "
                   'reinicien els punts i comença el set següent.',
        'invalid': 'Introduïu un títol, un número de set positiu i nombres enters no negatius de sets guanyats.',
        'display_settings': 'Configuració de pantalla',
        'display_error': 'Comproveu la configuració de pantalla de Windows.',
        'direction': "Esquerra i dreta es refereixen a la pantalla de l'àrbitre.",
        'single': 'Mode de pantalla única',
        'help': 'Connecteu un portàtil a un monitor extern o televisor i seleccioneu Amplia al Windows. Els resultats de '
                "l'àrbitre i del públic es mostren invertits i sincronitzats en temps real.",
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
        'confirm': 'Të regjistrohet {winner} si fitues i setit {game}? Pikët: {score}. Fituesit i shtohet një set, pikët '
                   'zerojnë dhe nis seti tjetër.',
        'invalid': 'Shkruani titullin, numrin pozitiv të setit dhe numrat e plotë jonegativë të seteve të fituara.',
        'display_settings': 'Cilësimet e ekranit',
        'display_error': 'Kontrolloni cilësimet e ekranit në Windows.',
        'direction': 'Majtas dhe djathtas i referohen ekranit të gjyqtarit.',
        'single': 'Modaliteti me një ekran',
        'help': 'Lidhni laptopin me monitor ose TV të jashtëm dhe zgjidhni Extend në Windows. Pikët në ekranet e gjyqtarit '
                'dhe publikut shfaqen anasjelltas dhe sinkronizohen në kohë reale.',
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
        'confirm': 'Zabeležim {winner} kot zmagovalca niza {game}? Izid: {score}. Zmagovalec dobi niz, točke se ponastavijo '
                   'in začne se naslednji niz.',
        'invalid': 'Vnesite naslov, pozitivno številko niza in nenegativna cela števila dobljenih nizov.',
        'display_settings': 'Nastavitve zaslona',
        'display_error': 'Preverite nastavitve zaslona Windows.',
        'direction': 'Levo in desno se nanašata na sodniški zaslon.',
        'single': 'En zaslon',
        'help': 'Prenosnik priključite na zunanji zaslon ali TV in v Windows izberite Razširi. Rezultati za sodnika in '
                'gledalce so obrnjeni in sinhronizirani v realnem času.',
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
        'confirm': 'Да се запише {winner} како победник на сет {game}? Резултат: {score}. Победникот добива еден сет, '
                   'поените се нулираат и почнува следниот сет.',
        'invalid': 'Внесете назив, позитивен број на сет и ненегативни цели броеви на освоени сетови.',
        'display_settings': 'Поставки за екран',
        'display_error': 'Проверете ги поставките за екран во Windows.',
        'direction': 'Лево и десно се однесуваат на екранот на судијата.',
        'single': 'Режим со еден екран',
        'help': 'Поврзете лаптоп со надворешен монитор или телевизор и изберете Extend во Windows. Резултатите за судијата '
                'и публиката се обратни и синхронизирани во реално време.',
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
        'confirm': '{winner}, {game}. setin galibi olarak kaydedilsin mi? Skor: {score}. Kazanan bir set alır, skor '
                   'sıfırlanır ve sonraki set başlar.',
        'invalid': 'Bir maç adı, pozitif set numarası ve negatif olmayan tam sayı set galibiyetleri girin.',
        'display_settings': 'Ekran ayarları',
        'display_error': 'Windows ekran ayarlarını kontrol edin.',
        'direction': 'Sol ve sağ, hakem ekranına göredir.',
        'single': 'Tek ekran modu',
        'help': "Dizüstü bilgisayarı harici monitöre veya TV'ye bağlayıp Windows ekran ayarlarında Genişlet'i seçin. Hakem "
                've seyirci skorları ters sırada ve anlık eşzamanlı görünür.',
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
        'confirm': '{winner} به عنوان برنده ست {game} ثبت شود؟ امتیاز: {score}. یک برد به تیم برنده افزوده می\u200cشود، '
                   'امتیازها صفر و ست بعدی آغاز می\u200cشود.',
        'invalid': 'عنوان مسابقه، شماره ست مثبت و تعداد صحیح نامنفی بردها را وارد کنید.',
        'display_settings': 'تنظیمات نمایشگر',
        'display_error': 'تنظیمات نمایشگر ویندوز را بررسی کنید.',
        'direction': 'چپ و راست بر اساس صفحه داور است.',
        'single': 'حالت تک\u200cنمایشگر',
        'help': 'لپ\u200cتاپ را به نمایشگر خارجی یا تلویزیون وصل کنید و در تنظیمات ویندوز Extend را انتخاب کنید. امتیازها '
                'در صفحه داور و تماشاگران با ترتیب معکوس و همزمان نمایش داده می\u200cشوند.',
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
        'confirm': '{winner} jamoasi {game}-set gʻolibi sifatida qayd etilsinmi? Hisob: {score}. Gʻolibga bitta set '
                   'qoʻshiladi, hisob nollanadi va keyingi set boshlanadi.',
        'invalid': 'Nom, musbat set raqami va manfiy boʻlmagan butun gʻalaba sonlarini kiriting.',
        'display_settings': 'Ekran sozlamalari',
        'display_error': 'Windows ekran sozlamalarini tekshiring.',
        'direction': 'Chap va oʻng hakam ekraniga nisbatan.',
        'single': 'Bitta ekran rejimi',
        'help': 'Noutbukni tashqi monitor yoki televizorga ulang va Windows sozlamalarida Extend ni tanlang. Hakam va '
                'tomoshabinlar hisobi teskari tartibda, real vaqtda sinxron koʻrsatiladi.',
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
        'confirm': 'ایا {winner} د {game} سیټ ګټونکی ثبت شي؟ نمرې: {score}. ګټونکي ته یو سیټ ورزیاتېږي، نمرې صفر کېږي او بل '
                   'سیټ پیلېږي.',
        'invalid': 'د سیالۍ نوم، د سیټ مثبته شمېره او د ګټلو سیټونو نامنفي صحیح شمېرې ولیکئ.',
        'display_settings': 'د پردې امستنې',
        'display_error': 'د Windows د پردې امستنې وګورئ.',
        'direction': 'چپ او ښی د حکم د پردې له مخې دي.',
        'single': 'د یوې پردې حالت',
        'help': 'لپټاپ له بهرنۍ پردې یا تلویزیون سره ونښلوئ او په Windows کې Extend وټاکئ. د حکم او نندارچیانو نمرې په '
                'سرچپه ترتیب او په یو وخت ښکاري.',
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
        'confirm': '{winner} командасын {game}-сет жеңімпазы ретінде тіркеу керек пе? Есеп: {score}. Жеңімпазға бір сет '
                   'қосылады, есеп нөлденіп, келесі сет басталады.',
        'invalid': 'Матч атауын, оң сет нөмірін және ұтқан сеттердің теріс емес бүтін сандарын енгізіңіз.',
        'display_settings': 'Экран баптаулары',
        'display_error': 'Windows экран баптауларын тексеріңіз.',
        'direction': 'Сол және оң төреші экранына қатысты.',
        'single': 'Бір экран режимі',
        'help': 'Ноутбукті сыртқы мониторға немесе теледидарға жалғап, Windows жүйесінде Кеңейту параметрін таңдаңыз. '
                'Төреші мен көрермен есептері кері ретпен және нақты уақытта көрсетіледі.',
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
        'confirm': '{winner} багийг {game}-р үеийн ялагчаар бүртгэх үү? Оноо: {score}. Ялагчид нэг үе нэмэгдэж, оноо '
                   'тэглэгдэн дараагийн үе эхэлнэ.',
        'invalid': 'Тоглолтын нэр, эерэг үеийн дугаар болон хожсон үеийн сөрөг бус бүхэл тоо оруулна уу.',
        'display_settings': 'Дэлгэцийн тохиргоо',
        'display_error': 'Windows дэлгэцийн тохиргоог шалгана уу.',
        'direction': 'Зүүн болон баруун нь шүүгчийн дэлгэцээр тодорхойлогдоно.',
        'single': 'Нэг дэлгэцийн горим',
        'help': 'Зөөврийн компьютерыг гадаад дэлгэц эсвэл зурагттай холбоод Windows-д Extend сонгоно уу. Шүүгч, үзэгчийн '
                'оноо урвуу байрлалаар бодит цагт синхрон харагдана.',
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
        'confirm': '{winner} komandası {game}-ci setin qalibi kimi qeyd edilsin? Hesab: {score}. Qalibə bir set əlavə '
                   'olunur, xal sıfırlanır və növbəti set başlayır.',
        'invalid': 'Oyun adı, müsbət set nömrəsi və mənfi olmayan tam set qələbəsi saylarını daxil edin.',
        'display_settings': 'Ekran parametrləri',
        'display_error': 'Windows ekran parametrlərini yoxlayın.',
        'direction': 'Sol və sağ hakim ekranına aiddir.',
        'single': 'Tək ekran rejimi',
        'help': 'Noutbuku xarici monitor və ya televizora qoşun, Windows-da Extend seçin. Hakim və tamaşaçı ekranlarında '
                'xallar əks sırada və real vaxtda göstərilir.',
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
        'confirm': '{winner} wek serketiya seta {game} were tomarkirin? Xal: {score}. Setek ji serketî re tê zêdekirin, xal '
                   'dibin sifir û seta din dest pê dike.',
        'invalid': 'Navê maçê, jimara pozîtîf a setê û jimarên tam ên ne negatîf ên setên bidestxistî binivîse.',
        'display_settings': 'Mîhengên ekranê',
        'display_error': 'Mîhengên ekranê yên Windowsê kontrol bike.',
        'direction': 'Çep û rast li gorî ekrana hakem in.',
        'single': 'Moda yek ekranê',
        'help': 'Laptopê bi ekranek derveyî an televîzyonê ve girê bide û di Windowsê de Extend hilbijêre. Xalên hakem û '
                'temaşevanan berevajî û di heman demê de nîşan didin.',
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
        'confirm': '{winner} به عنوان برنده ست {game} ثبت شود؟ نمرات: {score}. یک ست به برنده افزوده می\u200cشود، نمرات صفر '
                   'می\u200cشود و ست بعدی آغاز می\u200cگردد.',
        'invalid': 'عنوان مسابقه، شماره مثبت ست و تعداد صحیح نامنفی ست\u200cهای برده را وارد کنید.',
        'display_settings': 'تنظیمات صفحه نمایش',
        'display_error': 'تنظیمات صفحه نمایش Windows را بررسی کنید.',
        'direction': 'چپ و راست بر اساس صفحه داور است.',
        'single': 'حالت یک صفحه',
        'help': 'کمپیوتر لپ\u200cتاپ را به مانیتور خارجی یا تلویزیون وصل کنید و در Windows گزینه Extend را انتخاب کنید. '
                'نمرات داور و تماشاگران به ترتیب معکوس و همزمان نمایش داده می\u200cشود.',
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
        'confirm': '{winner} командасын {game}-сеттин жеңүүчүсү катары каттайбызбы? Упай: {score}. Жеңүүчүгө бир сет '
                   'кошулат, упайлар нөлдөнүп кийинки сет башталат.',
        'invalid': 'Мелдештин атын, оң сет номерин жана уткан сеттердин терс эмес бүтүн сандарын кириңиз.',
        'display_settings': 'Экран жөндөөлөрү',
        'display_error': 'Windows экран жөндөөлөрүн текшериңиз.',
        'direction': 'Сол жана оң калыстын экранына жараша.',
        'single': 'Бир экран режими',
        'help': 'Ноутбукту тышкы мониторго же сыналгыга туташтырып, Windows ичинде Extend тандаңыз. Калыс менен '
                'көрүүчүлөрдүн упайлары тескери тартипте жана реалдуу убакытта көрсөтүлөт.',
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
        'confirm': '{winner} ҳамчун ғолиби сети {game} сабт шавад? Холҳо: {score}. Ба ғолиб як сет илова мешавад, холҳо '
                   'сифр мешаванд ва сети нав оғоз меёбад.',
        'invalid': 'Ном, рақами мусбати сет ва ададҳои бутуни ғайриманфии сетҳои бурдаро ворид кунед.',
        'display_settings': 'Танзимоти экран',
        'display_error': 'Танзимоти экрани Windows-ро санҷед.',
        'direction': 'Чап ва рост нисбат ба экрани довар мебошанд.',
        'single': 'Ҳолати як экран',
        'help': 'Ноутбукро ба монитор ё телевизори беруна пайваст кунед ва дар Windows Extend-ро интихоб кунед. Холҳои '
                'довар ва тамошобинон ба тартиби баръакс ва ҳамзамон намоиш дода мешаванд.',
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
        'confirm': '{winner} topary {game}-nji setiň ýeňijisi hökmünde ýazga alynmalymy? Hasap: {score}. Ýeňijä bir set '
                   'goşulýar, utuklar nollanýar we indiki set başlanýar.',
        'invalid': 'Ýaryşyň adyny, položitel set belgisini we ýeňiş gazanylan setleriň otrisatel däl bitin sanlaryny '
                   'giriziň.',
        'display_settings': 'Ekran sazlamalary',
        'display_error': 'Windows ekran sazlamalaryny barlaň.',
        'direction': 'Çep we sag eminiň ekrany boýunça kesgitlenýär.',
        'single': 'Bir ekran düzgüni',
        'help': 'Noutbugy daşarky monitora ýa-da telewizora birikdiriň we Windows-da Extend saýlaň. Emin we tomaşaçy '
                'ekranlarynda hasap ters tertipde we şol bir wagtda görkezilýär.',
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
        'confirm': 'Registrar {winner} como vencedor do set {game}? Placar: {score}. O vencedor ganha um set, o placar é '
                   'zerado e o próximo set começa.',
        'invalid': 'Informe o título, um número de set positivo e quantidades inteiras não negativas de sets vencidos.',
        'display_settings': 'Configurações de tela',
        'display_error': 'Verifique as configurações de tela do Windows.',
        'direction': 'Esquerda e direita referem-se à tela do árbitro.',
        'single': 'Modo de tela única',
        'help': 'Conecte o notebook a um monitor externo ou TV e selecione Estender nas configurações do Windows. Os '
                'placares do árbitro e do público aparecem invertidos e sincronizados em tempo real.',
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
        'confirm': '{winner} huñuta {game} pukllaypa atipaqnin hina qillqanchikchu? Yupay: {score}. Huk atipasqa pukllay '
                   "yapakun, yupaykuna ch'usaqman kutin, qatiq pukllay qallarin.",
        'invalid': "Pukllaypa sutinta, hukmanta aswan hatun yupayninta, atipasqa pukllaykunapa mana minus kaq hunt'a "
                   'yupayninkunata qillqay.',
        'display_settings': 'Pantallapa kamachiykuna',
        'display_error': 'Windows pantallapa kamachiykunata qhaway.',
        'direction': "Lluq'i, paña taripaqpa pantallanman hina.",
        'single': 'Huk pantalla',
        'help': 'Laptopta hawa pantallaman utaq TV-man tinkichiy, Windows nisqapi Extend akllay. Taripaqpa qhawaqkunapa '
                'yupayninkuna tikrasqa, kikin pachapi rikuchikun.',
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
        'confirm': "Oñemboguapýta {winner} pe ñembosarái {game} ipu'akávamo? Punto: {score}. Oñembojoapy peteĩ victoria, "
                   'punto oho cero-pe ha oñepyrũ ambue ñembosarái.',
        'invalid': "Emoinge téra, papapy positivo ha papapy entero ndaha'éiva negativo umi victoria rehegua.",
        'display_settings': 'Pantalla ñemboheko',
        'display_error': 'Ehecha Windows pantalla ñemboheko.',
        'direction': "Asu ha akatúa he'ise hu'ãhára pantalla-pe.",
        'single': 'Peteĩ pantalla',
        'help': "Embojoaju laptop monitor térã TV rehe ha eiporavo Extend Windows-pe. Punto hu'ãhára ha ohecháva "
                'pantalla-pe ojere ha oñembojoja upe aravoitépe.',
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
        'confirm': '{winner} tamax {game} anatawin atipiripjam qillqataspati? Puntos: {score}. Mä atipaw yapxatasi, puntos '
                   "cero ukar kutt'i, jutir anataw qallti.",
        'invalid': "Anatawi suti, positivo anatawi jakhüwi, jan negativo enteros atipata jakhüwinak qillqt'aña.",
        'display_settings': 'Pantalla wakichawi',
        'display_error': 'Windows pantalla wakichawinak uñakipaña.',
        'direction': "Ch'iqa kupi taripirina pantallaparjamawa.",
        'single': 'Mä pantalla',
        'help': "Laptop uk anqa monitor jan ukax TV ukar chikt'ayaña, Windows ukan Extend ajlliña. Taripiri ukat "
                "uñch'ukirinakana puntos tikrata ukhamarak pachpankiwa.",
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
        'confirm': 'Je, {winner} arekodiwe kama mshindi wa seti {game}? Alama: {score}. Mshindi anaongezewa seti moja, '
                   'alama zinawekwa sifuri na seti inayofuata inaanza.',
        'invalid': 'Weka jina la mechi, namba chanya ya seti na idadi kamili zisizo hasi za seti zilizopatikana kwa '
                   'ushindi.',
        'display_settings': 'Mipangilio ya skrini',
        'display_error': 'Angalia mipangilio ya skrini ya Windows.',
        'direction': 'Kushoto na kulia vinahusu skrini ya mwamuzi.',
        'single': 'Hali ya skrini moja',
        'help': 'Unganisha kompyuta mpakato na skrini ya nje au TV na uchague Extend katika Windows. Alama za mwamuzi na '
                'watazamaji huonyeshwa kwa mpangilio wa kinyume na kusawazishwa papo hapo.',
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
        'confirm': 'A rubuta {winner} a matsayin mai nasarar set {game}? Maki: {score}. Za a ƙara set ɗaya ga mai nasara, a '
                   'mayar da maki sifili, a fara set na gaba.',
        'invalid': 'Shigar da suna, lambar set mai kyau da cikakkun lambobin set da aka ci waɗanda ba su da ƙasa da sifili.',
        'display_settings': 'Saitunan allo',
        'display_error': 'Duba saitunan allo na Windows.',
        'direction': 'Hagu da dama bisa allon alkalin wasa ne.',
        'single': 'Yanayin allo ɗaya',
        'help': 'Haɗa kwamfutar tafi-da-gidanka zuwa allo na waje ko TV, zaɓi Extend a Windows. Makin alkalin wasa da masu '
                'kallo suna bayyana a jere akasin juna kuma suna daidaituwa nan take.',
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
        'confirm': '{winner} የዙር {game} አሸናፊ ሆኖ ይመዝገብ? ነጥብ፦ {score}። አንድ ዙር ይጨመራል፣ ነጥብ ዜሮ ይሆናል፣ ቀጣዩ ዙር ይጀምራል።',
        'invalid': 'ስም፣ ከዜሮ በላይ የዙር ቁጥር እና የድል ዙሮች አሉታዊ ያልሆኑ ሙሉ ቁጥሮች ያስገቡ።',
        'display_settings': 'የማሳያ ቅንብሮች',
        'display_error': 'የWindows ማሳያ ቅንብሮችን ያረጋግጡ።',
        'direction': 'ግራና ቀኝ የዳኛውን ማያ ይመለከታሉ።',
        'single': 'ነጠላ ማያ ሁነታ',
        'help': 'ላፕቶፕን ከውጫዊ ማሳያ ወይም ቲቪ ጋር ያገናኙ፤ በWindows Extend ይምረጡ። የዳኛና የተመልካቾች ነጥቦች በተቃራኒ ቅደም ተከተል በቅጽበት ይመሳሰላሉ።',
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
        'confirm': 'Ṣe a ó ṣàkọsílẹ̀ {winner} gẹ́gẹ́ bí aṣẹ́gun eré {game}? Àmì: {score}. A fi eré kan kún aṣẹ́gun, àmì '
                   'padà sí òdo, eré tuntun bẹ̀rẹ̀.',
        'invalid': 'Tẹ orúkọ, nọ́ńbà eré tó ju òdo lọ àti iye odidi tí kò kéré ju òdo lọ fún eré tí a ṣẹ́gun.',
        'display_settings': 'Ètò ojú ìbòjú',
        'display_error': 'Ṣàyẹ̀wò ètò ojú ìbòjú Windows.',
        'direction': 'Òsì àti ọ̀tún jẹ́ ti ojú ìbòjú adájọ́.',
        'single': 'Ojú ìbòjú kan',
        'help': 'So kọ̀ǹpútà alágbèéká mọ́ ojú ìbòjú òde tàbí TV, yan Extend ní Windows. Àmì adájọ́ àti olùwò hàn ní '
                'ìtòlẹ́sẹẹsẹ òdìkejì ní àkókò kan náà.',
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
        'confirm': 'Teken {winner} as wenner van stel {game} aan? Telling: {score}. Die wenner kry een stel, die telling '
                   'word teruggestel en die volgende stel begin.',
        'invalid': "Voer 'n wedstrydnaam, positiewe stelnommer en nie-negatiewe heelgetalle vir stelle gewen in.",
        'display_settings': 'Skerminstellings',
        'display_error': 'Kontroleer die Windows-skerminstellings.',
        'direction': 'Links en regs verwys na die skeidsregterskerm.',
        'single': 'Enkelskermmodus',
        'help': "Koppel 'n skootrekenaar aan 'n eksterne monitor of TV en kies Extend in Windows. Die skeidsregter en "
                'toeskouers se tellings word omgekeerd getoon en intyds gesinchroniseer.',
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
        'confirm': 'Qopha {winner} njengomnqobi wesethi {game}? Amaphuzu: {score}. Umnqobi uthola isethi eyodwa, amaphuzu '
                   'abuyela kuziro bese kuqala isethi elandelayo.',
        'invalid': 'Faka igama lomdlalo, inombolo yesethi engaphezu kukaziro nezinombolo eziphelele ezingekho ngaphansi '
                   'kukaziro zamasethi awiniwe.',
        'display_settings': 'Izilungiselelo zesikrini',
        'display_error': 'Hlola izilungiselelo zesikrini ku-Windows.',
        'direction': 'Kwesobunxele nakwesokudla kubhekisela esikrinini sikanompempe.',
        'single': 'Imodi yesikrini esisodwa',
        'help': 'Xhuma ilaptop emonitheni yangaphandle noma i-TV, ukhethe Extend ku-Windows. Amaphuzu kanompempe '
                'nawababukeli aphendukile futhi avumelaniswa ngesikhathi sangempela.',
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
        'confirm': 'Ma loo diiwaangeliyaa {winner} guuleystaha setka {game}? Dhibco: {score}. Guuleystaha waxaa loo daraa '
                   'hal set, dhibcaha eber ayaa laga dhigaa, setka xigana wuu bilaabmaa.',
        'invalid': 'Geli magaca, lambarka setka oo togan iyo tirooyin dhan oo aan tabanayn oo setyada la guuleystay.',
        'display_settings': 'Dejinta shaashadda',
        'display_error': 'Hubi dejinta shaashadda Windows.',
        'direction': 'Bidix iyo midig waxay ku salaysan yihiin shaashadda garsooraha.',
        'single': 'Hal shaashad',
        'help': 'Ku xir laptop-ka shaashad dibadeed ama TV, ka dooro Extend gudaha Windows. Dhibcaha garsooraha iyo '
                'daawadayaasha waxay u muuqdaan si rogan oo isku wakhti ah.',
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
        'confirm': 'A ga-edekọ {winner} dị ka onye mmeri nke setị {game}? Akara: {score}. Onye mmeri na-enweta otu setị, '
                   'akara alaghachi efu, setị ọzọ amalite.',
        'invalid': 'Tinye aha, ọnụọgụ setị karịrị efu na ọnụọgụ zuru ezu na-abụghị nke na-erughị efu maka setị e meriri.',
        'display_settings': 'Ntọala ihuenyo',
        'display_error': 'Lelee ntọala ihuenyo Windows.',
        'direction': 'Aka ekpe na aka nri dabere na ihuenyo onye ọka ikpe.',
        'single': 'Ụdị otu ihuenyo',
        'help': "Jikọọ laptọọpụ na ihuenyo mpụga ma ọ bụ TV, họrọ Extend n'ime Windows. Akara onye ọka ikpe na ndị na-ekiri "
                "na-apụta n'usoro ntụgharị ma na-emekọrịta ozugbo.",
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

# “队伍面板颜色”支持全部 60 种语言。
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
        root.title("Whisker Photo Scoreboard v2.1.8 — " + self.tr("control"))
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
            ("reset", self.reset),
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
        self.make_button(bottom, "about", self.show_about, 0, 2, compact=True)
        self.refresh_language()
        root.bind("<KeyPress>", self.on_key)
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
        window.title("Whisker Photo Scoreboard v2.1.8 — " + self.tr("audience"))
        window.configure(bg="#101820")
        window.protocol("WM_DELETE_WINDOW", self.close_app)
        board = tk.Canvas(window, bg="#101820", highlightthickness=0)
        board.pack(fill="both", expand=True)
        self.audience_window, self.audience_board = window, board
        board.bind("<Configure>", self.redraw)
        window.bind("<KeyPress>", self.on_key)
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
                        confirm=False, language_code=None):
        """二次确认和提示使用内嵌面板；语言确认可显示目标语言按钮。"""
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            title, log_kind, cancel_action=on_cancel, max_height=420)
        ttk.Label(panel, text=message, wraplength=500, justify="left").pack(fill="x", pady=(8, 10))
        buttons = ttk.Frame(footer)
        buttons.pack(anchor="center")
        labels = TRANSLATIONS[language_code or self.lang]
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
        value = TRANSLATIONS[self.lang][key]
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
        return ("Z " + self.tr("left_plus") + "    X " + self.tr("left_minus")
                + "    F " + self.tr("swap") + "    T " + self.tr("reset")
                + "    N " + self.tr("right_minus") + "    M " + self.tr("right_plus")
                + "    F11 " + self.tr("fullscreen") + "    Esc " + self.tr("exit_fullscreen")
                + "\n" + self.tr("direction" if self.secondary else "single"))

    def refresh_language(self):
        self.root.title("Whisker Photo Scoreboard v2.1.8 — " + self.tr("control"))
        if self.audience_window is not None:
            self.audience_window.title("Whisker Photo Scoreboard v2.1.8 — " + self.tr("audience"))
        for widget, key in self.localized_widgets:
            widget.configure(text=self.tr(key))
        self.timer_button.configure(text=self.tr("pause" if self.clock.running else "start"))
        self.lang_button.configure(text=self.tr("language") + " · " + LANGUAGE_NAMES[self.lang])
        self.shortcut_label.configure(text=self.shortcut_text())

    def set_default_city_names(self, code):
        cities = TRANSLATIONS[code]
        setattr(self.model, self.control_side("left") + "_name", cities["default_left"])
        setattr(self.model, self.control_side("right") + "_name", cities["default_right"])

    def show_language(self):
        """六十种语言以双栏内嵌面板呈现，不建立独立菜单或窗口。"""
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            self.tr("language"), "language selection", max_height=640)
        choices = ttk.Frame(panel)
        choices.pack(fill="x")
        for col in range(2):
            choices.columnconfigure(col, weight=1, uniform="language_choices")
        focusables = []
        for index, (code, label) in enumerate(LANGUAGE_NAMES.items()):
            current = code == self.lang
            button = ttk.Button(choices, text=("✓ " if current else "") + label,
                command=lambda c=code: self._inline_action(
                    editor, lambda: self.set_language(c)))
            button.grid(row=index//2, column=index%2, sticky="ew", padx=4, pady=4, ipady=5)
            if current:
                # 当前语言已选定，无需再次提交。
                button.state(["disabled"])
            else:
                focusables.append(button)
                button.bind("<Return>", lambda e, b=button: (b.invoke(), "break")[1])
        cancel = ttk.Button(footer, text=self.tr("cancel"),
                            command=lambda: self._inline_action(editor))
        cancel.pack(anchor="e")
        cancel.bind("<Return>", lambda e: (cancel.invoke(), "break")[1])
        focusables.append(cancel)
        self._setup_inline_panel_keys(editor, panel, canvas, focusables)

    def set_language(self, code):
        if not self._may_operate() or code == self.lang or code not in LANGUAGE_NAMES:
            return
        target = TRANSLATIONS[code]

        def apply_language():
            if self._closing:
                return
            previous = TRANSLATIONS[self.lang]
            next_language = TRANSLATIONS[code]
            # 保留既有逻辑：手动保存的队名及自定义比赛名称不被翻译覆盖。
            if not self.names_customized:
                self.set_default_city_names(code)
            if self.model.title == previous["default_title"]:
                self.model.title = next_language["default_title"]
            self.lang = code
            self.refresh_language()
            self.redraw()
            self.board.focus_set()

        # 与原语言确认框一致，确认文字及按钮使用目标语言；
        # 否或 Esc 返回语言列表，不修改语言与比赛数据。
        self._inline_message(target["language"],
            target["confirm_language"].format(language=LANGUAGE_NAMES[code]),
            "language confirmation", apply_language, on_cancel=self.show_language,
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
        labels = TRANSLATIONS[language_code or self.lang]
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

        line("Whisker Photo Scoreboard v2.1.8", 20, "#78C8EC", (2, 10), True)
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

    def show_help(self):
        if not self._may_operate():
            return
        editor, panel, footer, canvas = self._create_inline_panel(
            self.tr("instructions"), "instructions", max_height=640)
        ttk.Label(panel, text="1. " + self.tr("help"),
                  wraplength=500, justify="left").pack(anchor="w")
        ttk.Label(panel, text="2. " + self.tr("shortcuts"),
                  font=(self.family, 12, "bold"), wraplength=500,
                  justify="left").pack(anchor="w", pady=(16, 7))
        table = ttk.Frame(panel)
        table.pack(fill="x")
        table.columnconfigure(1, weight=1)
        for i, (key, label) in enumerate([
            ("Z", "left_plus"), ("M", "right_plus"), ("X", "left_minus"), ("N", "right_minus"),
            ("F", "swap"), ("T", "reset"), ("F11", "fullscreen"), ("Esc", "fullscreen")
        ]):
            ttk.Label(table, text=key, font=("Arial", 11, "bold")).grid(
                row=i, column=0, sticky="nw", padx=(0, 20), pady=2)
            value = self.tr("exit_fullscreen") if key == "Esc" else self.tr(label)
            ttk.Label(table, text=value, wraplength=420, justify="left").grid(
                row=i, column=1, sticky="nw", pady=2)
        ttk.Label(panel, text=self.tr("direction"), wraplength=500,
                  justify="left").pack(anchor="w", pady=10)
        ok = ttk.Button(footer, text=self.tr("ok"),
                        command=lambda: self._inline_action(editor))
        ok.pack(anchor="e")
        ok.bind("<Return>", lambda e: (ok.invoke(), "break")[1])
        self._setup_inline_panel_keys(editor, panel, canvas, [ok])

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
        ttk.Label(panel, text=msg, wraplength=500, justify="left").pack(fill="x", pady=(8, 10))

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
        key = event.keysym.lower()

        if key == "f11":
            self.toggle_fullscreen()
            return "break"

        if key == "escape" and self.fullscreen:
            self.toggle_fullscreen()
            return "break"

        # Windows 中 0x0008 是 Num Lock，不能用它过滤 Alt。
        # 忽略各种锁定键状态；只过滤实际按住的 Shift、Ctrl、Alt。
        alt_mask = 0x0010 if sys.platform == "win32" else 0x0008
        if event.state & (0x0001 | 0x0004 | alt_mask):
            return

        actions = {
            "z": lambda: self.change("left", 1),
            "x": lambda: self.change("left", -1),
            "t": self.reset,
            "f": self.swap,
            "n": lambda: self.change("right", -1),
            "m": lambda: self.change("right", 1),
        }

        if key in actions:
            actions[key]()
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
        lifecycle_log("application v2.1.8 started")
        root.mainloop()
        return 0
    except Exception as exc:
        locations = " > ".join(f"{f.name}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__))
        lifecycle_log("application error: " + type(exc).__name__ + " at " + locations)
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.MessageBoxW(None,
                    "Unable to start or run the application. Please check the shutdown.log file.",
                    "Whisker Photo Scoreboard v2.1.8", 0x10)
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
