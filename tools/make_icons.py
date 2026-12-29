#!/usr/bin/env python3
"""숨은돈레이더 아이콘 생성 — 레이더 링 + 골드 포인터 + 에메랄드 신호점."""
import os, io
from playwright.sync_api import sync_playwright
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'icons')
os.makedirs(OUT, exist_ok=True)


def html(maskable=False):
    pad = 0.68 if maskable else 0.80
    radius = 0 if maskable else 108
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
    html,body{{margin:0;padding:0;width:512px;height:512px;background:transparent}}
    .icon{{position:relative;width:512px;height:512px;border-radius:{radius}px;overflow:hidden;
      background:radial-gradient(360px 260px at 88% 0%, rgba(227,190,87,.32), transparent 70%),
                 linear-gradient(150deg,#0D1B2A 0%,#152B44 55%,#224467 100%);
      display:flex;align-items:center;justify-content:center}}
    .ring{{position:absolute;inset:{'34' if maskable else '24'}px;border:2px solid rgba(227,190,87,.42);border-radius:{'0' if maskable else '86'}px}}
    .glow{{position:absolute;left:50%;top:50%;width:300px;height:300px;margin:-150px 0 0 -150px;border-radius:50%;
      background:radial-gradient(circle, rgba(227,190,87,.16) 0%, transparent 68%)}}
    svg{{position:relative;z-index:1;width:{int(512*pad)}px;height:{int(512*pad)}px}}
    </style></head><body><div class="icon"><div class="ring"></div><div class="glow"></div>
    <svg viewBox="0 0 64 64" fill="none">
      <defs>
        <linearGradient id="g" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#F3DFA6"/><stop offset=".55" stop-color="#E3BE57"/><stop offset="1" stop-color="#C9A227"/>
        </linearGradient>
      </defs>
      <circle cx="32" cy="34" r="23" stroke="url(#g)" stroke-width="3" opacity=".42"/>
      <circle cx="32" cy="34" r="15.5" stroke="url(#g)" stroke-width="3.2" opacity=".85"/>
      <circle cx="32" cy="34" r="8" stroke="url(#g)" stroke-width="3.2"/>
      <path d="M32 34 49.5 20" stroke="url(#g)" stroke-width="3.6" stroke-linecap="round"/>
      <circle cx="39.5" cy="45.5" r="3.1" fill="#35C79A"/>
      <circle cx="39.5" cy="45.5" r="6.6" stroke="#35C79A" stroke-width="1.6" opacity=".5"/>
      <circle cx="21.5" cy="24.5" r="2.3" fill="url(#g)"/>
      <circle cx="47" cy="41" r="2" fill="url(#g)" opacity=".8"/>
      <circle cx="32" cy="34" r="3.2" fill="url(#g)"/>
      <path d="M32 6v5M54 34h-5M32 62v-5M10 34h5" stroke="url(#g)" stroke-width="2.6" stroke-linecap="round" opacity=".9"/>
    </svg></div></body></html>'''


with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={'width': 512, 'height': 512}, device_scale_factor=1)
    imgs = {}
    for maskable in (False, True):
        page.set_content(html(maskable))
        page.wait_for_timeout(150)
        png = page.screenshot(omit_background=(maskable is False))
        name = 'maskable' if maskable else 'std'
        imgs[name] = Image.open(io.BytesIO(png)).convert('RGBA')
    b.close()


def save(img, name, size):
    im = img.resize((size, size), Image.LANCZOS)
    im.save(os.path.join(OUT, name), optimize=True)


std = imgs['std']; mask = imgs['maskable']
save(std, 'icon-512.png', 512)
save(std, 'icon-192.png', 192)
save(std, 'favicon-32.png', 32)
save(std, 'favicon.png', 32)
save(std, 'icon-16.png', 16)
save(std, 'apple-touch-icon.png', 180)
save(mask, 'icon-512-maskable.png', 512)
save(mask, 'icon-192-maskable.png', 192)
print('done', sorted(os.listdir(OUT)))
