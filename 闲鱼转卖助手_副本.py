#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
闲鱼转卖助手 V2.0 - 功能副本（仅依赖 Python 标准库）
原始软件：闲鱼转卖助手2.0【无鱼小铺版】
功能：从闲鱼搜索商品 -> 显示列表 -> 右键查看详情 -> 一键转卖（下载图片、上传到阿奇索、发布）

完善功能：
- 账号管理（添加/删除/切换/保存，带保存和删除按钮）
- 美化后的 UI 界面
- 当前账号识别显示
- 已转卖商品自动过滤（本地记录，可开关）
- 账号操作日志记录
- 滚动自动加载
- 全自动批量模式
- 直接进入主界面，左上角添加/切换账户
- 输入 Cookie 时实时检测有效性
- 设置菜单与工具开关
"""

import re
import os
import sys
import time
import json
import glob
import hashlib
import webbrowser
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from urllib.parse import urlparse, urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from datetime import datetime

# ==================== 全局变量 ====================
page_number = 1
current_sort_column = None
reverse_sort = False

goofish_cookies = {}
agiso_cookies = {}
user_authorization = ''
current_account_name = ''

prices = []
original_prices = []  # 采集到的原价
titles = []
full_descs = []  # 完整描述（用于发布）
want_counts = []
item_ids = []
ccat_ids = []
urls = []
user_nicks = []
areas = []

global_image_ids = []
global_oss_keys = []
global_agiso_img_urls = []
global_describe = []
global_search_img_urls = []  # 搜索结果缓存的图片URL（绕过详情接口风控）

custom_price_entry = None
root = None
tree = None
log_text = None
account_label = None
account_name_label = None

# 控制开关
FILTER_PUBLISHED = None

# 全自动批量模式变量
auto_batch_running = False
auto_batch_thread = None
auto_batch_btn = None
auto_batch_delay = 3
auto_batch_max_count = 0

# 持久化文件（兼容 exe 打包：exe 所在目录）
if getattr(sys, 'frozen', False):
    _BASE_DIR = os.path.dirname(sys.executable)
else:
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLISHED_FILE = os.path.join(_BASE_DIR, 'published_items.json')
ACCOUNTS_FILE = os.path.join(_BASE_DIR, 'accounts.json')
LOG_FILE = os.path.join(_BASE_DIR, 'account_log.txt')
SETTINGS_FILE = os.path.join(_BASE_DIR, 'settings.json')

published_item_ids = set()
accounts = []
settings = {}

# ==================== 设计令牌（Linear 风格） ====================
# 来源：pywebgui (https://github.com/pedroaba/pywebgui) Linear 主题
# 色彩：靛蓝强调色，深色背景，层次分明
PRIMARY_COLOR = '#5e6ad2'      # Linear 靛蓝强调色 (ACCENT)
SUCCESS_COLOR = '#30D158'      # 绿色
WARNING_COLOR = '#FF9F0A'      # 橙色
DANGER_COLOR = '#FF453A'       # 红色
BG_COLOR = '#1b1c1e'           # Linear 深色背景 (SURFACE)
CARD_BG = '#222326'            # Linear 控件背景 (CONTROL)
TEXT_PRIMARY = '#f7f8f8'       # Linear 主文字 (INK)
TEXT_SECONDARY = '#a0a0a7'     # Linear 次要文字 (MUTED)
BORDER_COLOR = '#36383e'       # Linear 边框 (BORDER)
ACCENT_BG = '#27292e'          # Linear 凸起背景 (RAISED)

# 省份名称 → 编码映射（发布时同步卖家地区）
PROVINCE_CODE_MAP = {
    '北京': '110000', '天津': '120000', '上海': '310000', '重庆': '500000',
    '广东': '440000', '江苏': '320000', '浙江': '330000', '山东': '370000',
    '河南': '410000', '河北': '130000', '四川': '510000', '湖北': '420000',
    '湖南': '430000', '福建': '350000', '安徽': '340000', '江西': '360000',
    '辽宁': '210000', '吉林': '220000', '黑龙江': '230000', '陕西': '610000',
    '山西': '140000', '甘肃': '620000', '青海': '630000', '云南': '530000',
    '贵州': '520000', '海南': '460000', '内蒙古': '150000', '广西': '450000',
    '西藏': '540000', '宁夏': '640000', '新疆': '650000', '香港': '810000',
    '澳门': '820000', '台湾': '710000',
}

# ==================== 持久化工具 ====================
def load_settings():
    global settings
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                settings = json.load(f)
    except Exception as e:
        settings = {}


def save_settings():
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log_message(f'保存设置失败: {e}')


def load_published_items():
    global published_item_ids
    try:
        if os.path.exists(PUBLISHED_FILE):
            with open(PUBLISHED_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                published_item_ids = set(data)
                log_message(f'已加载 {len(published_item_ids)} 条已发布记录')
    except Exception as e:
        log_message(f'加载已发布记录失败: {e}')
        published_item_ids = set()


def save_published_items():
    try:
        with open(PUBLISHED_FILE, 'w', encoding='utf-8') as f:
            json.dump(list(published_item_ids), f, ensure_ascii=False, indent=2)
    except Exception as e:
        log_message(f'保存已发布记录失败: {e}')


def mark_item_published(item_id):
    published_item_ids.add(item_id)
    save_published_items()
    log_message(f'商品 [{item_id}] 已标记为已发布')


def is_item_published(item_id):
    return item_id in published_item_ids


def load_accounts():
    global accounts
    try:
        if os.path.exists(ACCOUNTS_FILE):
            with open(ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
                accounts = json.load(f)
                log_message(f'已加载 {len(accounts)} 个账号')
    except Exception as e:
        log_message(f'加载账号失败: {e}')
        accounts = []


def save_accounts():
    try:
        with open(ACCOUNTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(accounts, f, ensure_ascii=False, indent=2)
        log_message('账号列表已保存到本地')
    except Exception as e:
        log_message(f'保存账号失败: {e}')


def log_message(msg):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    line = f'[{timestamp}] {msg}\n'
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(line)
    except:
        pass
    if log_text and root:
        root.after(0, lambda: _append_log(line))


def _append_log(line):
    try:
        log_text.configure(state='normal')
        log_text.insert('end', line)
        log_text.see('end')
        log_text.configure(state='disabled')
    except Exception as e:
        # CTkTextbox 兼容回退
        try:
            log_text.insert('end', line)
            log_text.see('end')
        except:
            pass


# ==================== HTTP 请求工具 ====================
class HttpClient:
    @staticmethod
    def get(url, headers=None, cookies=None, timeout=30, params=None):
        if headers is None:
            headers = {}
        full_url = url
        if params:
            full_url += '?' + urlencode(params)
        req = Request(full_url, headers=headers, method='GET')
        if cookies:
            cookie_str = '; '.join(f'{k}={v}' for k, v in cookies.items())
            req.add_header('Cookie', cookie_str)
        try:
            with urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                return type('Response', (), {
                    'status': resp.status,
                    'text': data.decode('utf-8', errors='replace'),
                    'content': data,
                    'json': lambda self=None: json.loads(data.decode('utf-8', errors='replace'))
                })()
        except HTTPError as e:
            return type('Response', (), {
                'status': e.code,
                'text': e.read().decode('utf-8', errors='replace'),
                'content': e.read(),
                'json': lambda self=None: {}
            })()
        except URLError as e:
            raise Exception(f'URL Error: {e}')

    @staticmethod
    def post(url, data=None, params=None, headers=None, cookies=None, timeout=30, json_body=None):
        if headers is None:
            headers = {}
        full_url = url
        if params:
            full_url += '?' + urlencode(params)
        body = None
        if json_body is not None:
            body = json.dumps(json_body, ensure_ascii=False).encode('utf-8')
            headers['Content-Type'] = 'application/json;charset=UTF-8'
        elif data is not None:
            if isinstance(data, str):
                body = data.encode('utf-8')
                if 'Content-Type' not in headers:
                    headers['Content-Type'] = 'application/x-www-form-urlencoded'
            elif isinstance(data, dict):
                body = urlencode(data).encode('utf-8')
                if 'Content-Type' not in headers:
                    headers['Content-Type'] = 'application/x-www-form-urlencoded'
            elif isinstance(data, (bytes, bytearray)):
                body = bytes(data)
        req = Request(full_url, data=body, headers=headers, method='POST')
        if cookies:
            cookie_str = '; '.join(f'{k}={v}' for k, v in cookies.items())
            req.add_header('Cookie', cookie_str)
        try:
            with urlopen(req, timeout=timeout) as resp:
                resp_data = resp.read()
                return type('Response', (), {
                    'status': resp.status,
                    'text': resp_data.decode('utf-8', errors='replace'),
                    'content': resp_data,
                    'json': lambda self=None: json.loads(resp_data.decode('utf-8', errors='replace'))
                })()
        except HTTPError as e:
            resp_data = e.read()
            return type('Response', (), {
                'status': e.code,
                'text': resp_data.decode('utf-8', errors='replace'),
                'content': resp_data,
                'json': lambda self=None: {}
            })()
        except URLError as e:
            raise Exception(f'URL Error: {e}')

    @staticmethod
    def download_file(url, headers=None, cookies=None, timeout=30):
        if headers is None:
            headers = {}
        req = Request(url, headers=headers, method='GET')
        if cookies:
            cookie_str = '; '.join(f'{k}={v}' for k, v in cookies.items())
            req.add_header('Cookie', cookie_str)
        with urlopen(req, timeout=timeout) as resp:
            return resp.read()


http = HttpClient()

# ==================== Cookie 解析 ====================
def parse_cookies(cookie_str):
    cookies = {}
    try:
        for item in cookie_str.split('; '):
            if '=' in item:
                key, value = item.split('=', 1)
                cookies[key.strip()] = value.strip()
    except ValueError:
        pass
    return cookies


# ==================== Cookie 验证 ====================
def validate_xianyu_cookies(goofish_cookies):
    url = 'https://passport.goofish.com/ac/account/queryLoginSettings.do?fromSite=77&appName=xianyu&bizEntrance=web'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0'
    }
    try:
        response = http.post(url, cookies=goofish_cookies, headers=headers)
        json_data = response.json()
        return json_data.get('code') == 0
    except Exception as e:
        log_message(f'闲鱼 Cookie 验证失败: {str(e)}')
        return False


def validate_agiso_cookies(agiso_cookies, authorization):
    url = 'https://aldsidle.agiso.com/api/User/GetUserInfo'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
        'Authorization': authorization,
        'Accept': 'application/json, text/plain, */*',
        'X-Requested-With': 'XMLHttpRequest',
        'Referer': 'https://aldsidle.agiso.com/'
    }
    try:
        response = http.get(url, cookies=agiso_cookies, headers=headers)
        return response.status == 200
    except Exception as e:
        log_message(f'阿奇索 Cookie 验证失败: {str(e)}')
        return False


# ==================== 账号管理 ====================
def open_account_manager():
    global accounts, current_account_name, goofish_cookies, agiso_cookies, user_authorization
    global account_name_label

    import customtkinter as ctk2
    dialog = ctk2.CTkToplevel(root)
    dialog.title('账号管理')
    dialog.geometry('900x750')
    dialog.minsize(800, 650)
    dialog.configure(fg_color='#1b1c1e')
    dialog.transient(root)
    dialog.grab_set()
    # 居中在主界面上
    root.update_idletasks()
    rx = root.winfo_x()
    ry = root.winfo_y()
    rw = root.winfo_width()
    rh = root.winfo_height()
    dx = rx + (rw - 900) // 2
    dy = ry + (rh - 750) // 2
    dialog.geometry(f'+{dx}+{dy}')
    # 居中在主界面上
    root.update_idletasks()
    rw = root.winfo_width()
    rh = root.winfo_height()
    rx = root.winfo_x()
    ry = root.winfo_y()
    dw = 900
    dh = 750
    dx = rx + (rw - dw) // 2
    dy = ry + (rh - dh) // 2
    dialog.geometry(f'{dw}x{dh}+{dx}+{dy}')

    # 按钮区域 - 先固定在底部
    btn_frame = tk.Frame(dialog, bg='#222326', highlightbackground='#27292e',
                         highlightthickness=1)
    btn_frame.pack(side='bottom', fill='x', padx=0, pady=0)

    inner = tk.Frame(btn_frame, bg='#222326')
    inner.pack(fill='both', expand=True, padx=24, pady=14)

    def make_btn(parent, text, command, color='#5e6ad2', width=14):
        btn = tk.Button(parent, text=text, command=command, bg=color, fg='white',
                       font=('Microsoft YaHei', 12, 'bold'), relief='flat',
                       padx=8, pady=10, cursor='hand2', width=width)
        btn.pack(side='left', padx=8)
        return btn

    # 标题栏
    title_bar = tk.Frame(dialog, bg='#222326', height=52)
    title_bar.pack(fill='x')
    title_bar.pack_propagate(False)
    tk.Label(title_bar, text='⚡ 账号管理', bg='#222326', fg='#5e6ad2',
             font=('Microsoft YaHei', 18, 'bold')).pack(side='left', padx=24, pady=14)

    # 账号列表
    list_frame = tk.Frame(dialog, bg='#27292e', highlightbackground='#5e6ad2',
                         highlightthickness=0)
    list_frame.pack(fill='both', expand=True, padx=16, pady=(12, 6))

    tk.Label(list_frame, text='  已保存账号列表', bg='#27292e', fg='#5e6ad2',
             font=('Microsoft YaHei', 13, 'bold')).pack(anchor='w', padx=12, pady=(12, 6))

    columns = ('name', 'status')
    acct_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=5)
    acct_tree.heading('name', text='账号名称')
    acct_tree.heading('status', text='状态')
    acct_tree.column('name', width=350)
    acct_tree.column('status', width=180, anchor='center')
    acct_tree.pack(fill='both', expand=True, padx=8, pady=(0, 8))

    acct_scroll = ttk.Scrollbar(list_frame, orient='vertical', command=acct_tree.yview)
    acct_scroll.pack(side='right', fill='y')
    acct_tree.configure(yscrollcommand=acct_scroll.set)

    def refresh_list():
        for row in acct_tree.get_children():
            acct_tree.delete(row)
        for acc in accounts:
            name = acc.get('name', '未命名')
            status = '已验证' if acc.get('verified', False) else '未验证'
            if name == current_account_name:
                status = '当前使用'
            acct_tree.insert('', 'end', values=(name, status))

    refresh_list()

    # ===== 事件绑定 =====
    def load_account_to_input(event=None):
        """单击/双击账号 → 加载到下方编辑区"""
        sel = acct_tree.selection()
        if not sel:
            return
        idx = acct_tree.index(sel[0])
        if idx >= len(accounts):
            return
        acc = accounts[idx]
        name_entry.delete(0, 'end')
        name_entry.insert(0, acc.get('name', ''))
        goofish_entry.delete('1.0', 'end')
        goofish_entry.insert('1.0', acc.get('goofish_cookie_str', ''))
        agiso_entry.delete('1.0', 'end')
        agiso_entry.insert('1.0', acc.get('agiso_cookie_str', ''))
        auth_entry.delete(0, 'end')
        auth_entry.insert(0, acc.get('agiso_authorization', ''))
        status_label.config(text=f'已加载账号 [{acc.get("name")}]，可编辑后点保存', foreground=PRIMARY_COLOR)

    def show_context_menu(event):
        """右键菜单"""
        sel = acct_tree.selection()
        if not sel:
            return
        idx = acct_tree.index(sel[0])
        if idx >= len(accounts):
            return
        acc = accounts[idx]
        menu = tk.Menu(acct_tree, tearoff=0)

        # 编辑用户信息（加载到输入区）
        menu.add_command(label='编辑用户信息', command=lambda: load_account_to_input())

        # 编辑名称
        def edit_name():
            new_name = simpledialog.askstring('修改名称', f'新名称:', initialvalue=acc.get('name', ''))
            if new_name and new_name.strip():
                old_name = acc.get('name', '')
                acc['name'] = new_name.strip()
                save_accounts()
                refresh_list()
                log_message(f'账号 [{old_name}] 重命名为 [{new_name.strip()}]')

        menu.add_command(label='编辑名称', command=edit_name)

        # 删除用户
        def delete_user():
            if messagebox.askyesno('确认', f'确定删除账号 [{acc.get("name")}] 吗？'):
                del accounts[idx]
                save_accounts()
                refresh_list()
                log_message(f'账号 [{acc.get("name")}] 已删除')

        menu.add_command(label='删除用户', command=delete_user)

        # 新增用户
        menu.add_separator()
        menu.add_command(label='新增用户', command=lambda: clear_input_fields())

        menu.tk_popup(event.x_root, event.y_root)

    def clear_input_fields():
        """清空输入区（新增用户）"""
        name_entry.delete(0, 'end')
        goofish_entry.delete('1.0', 'end')
        agiso_entry.delete('1.0', 'end')
        auth_entry.delete(0, 'end')
        status_label.config(text='新增账号，请填写信息', foreground=WARNING_COLOR)

    # 绑定事件
    acct_tree.bind('<Button-1>', load_account_to_input)      # 单击
    acct_tree.bind('<Double-1>', load_account_to_input)      # 双击
    acct_tree.bind('<Button-3>', show_context_menu)          # 右键

    # 输入区域 - 紧凑布局
    input_frame = tk.Frame(dialog, bg='#222326', highlightbackground='#27292e',
                           highlightthickness=1)
    input_frame.pack(fill='x', padx=15, pady=3)

    # 输入区标题
    tk.Label(input_frame, text='  添加/编辑账号信息', bg='#222326', fg='#5e6ad2',
             font=('Microsoft YaHei', 12, 'bold')).pack(anchor='w', padx=8, pady=(8, 4))

    content_frame = tk.Frame(input_frame, bg='#222326')
    content_frame.pack(fill='x', padx=8, pady=(0, 8))

    row0 = tk.Frame(content_frame, bg='#222326')
    row0.pack(fill='x', pady=4)
    tk.Label(row0, text='账号名称:', bg='#222326', fg='#a0a0b0',
             font=('Microsoft YaHei', 10)).pack(side='left')
    name_entry = tk.Entry(row0, width=55, font=('Microsoft YaHei', 10),
                          bg='#27292e', fg='white', insertbackground='white',
                          relief='flat', highlightthickness=0)
    name_entry.pack(side='left', padx=6, fill='x', expand=True)

    row1 = tk.Frame(content_frame, bg='#222326')
    row1.pack(fill='x', pady=4)
    tk.Label(row1, text='闲鱼 Cookie:', bg='#222326', fg='#a0a0b0',
             font=('Microsoft YaHei', 10)).pack(side='left')
    goofish_entry = tk.Text(row1, width=75, height=3, font=('Consolas', 9),
                            bg='#27292e', fg='white', insertbackground='white',
                            relief='flat', highlightthickness=0)
    goofish_entry.pack(side='left', padx=6, fill='x', expand=True)

    row2 = tk.Frame(content_frame, bg='#222326')
    row2.pack(fill='x', pady=4)
    tk.Label(row2, text='阿奇索 Cookie:', bg='#222326', fg='#a0a0b0',
             font=('Microsoft YaHei', 10)).pack(side='left')
    agiso_entry = tk.Text(row2, width=75, height=3, font=('Consolas', 9),
                          bg='#27292e', fg='white', insertbackground='white',
                          relief='flat', highlightthickness=0)
    agiso_entry.pack(side='left', padx=6, fill='x', expand=True)

    row3 = tk.Frame(content_frame, bg='#222326')
    row3.pack(fill='x', pady=4)
    tk.Label(row3, text='Authorization:', bg='#222326', fg='#a0a0b0',
             font=('Microsoft YaHei', 10)).pack(side='left')
    auth_entry = tk.Entry(row3, width=120, font=('Consolas', 9),
                          bg='#27292e', fg='white', insertbackground='white',
                          relief='flat', highlightthickness=0)
    auth_entry.pack(side='left', padx=6, fill='x', expand=True)

    # 状态标签
    status_label = tk.Label(input_frame, text='', font=('Microsoft YaHei', 10),
                           bg='#222326', fg='#a0a0b0', anchor='w')
    status_label.pack(anchor='w', padx=12, pady=(0, 8))

    def check_cookie_valid():
        g_cookie = goofish_entry.get('1.0', 'end-1c').strip()
        a_cookie = agiso_entry.get('1.0', 'end-1c').strip()
        auth = auth_entry.get().strip()
        if not g_cookie or not a_cookie or not auth:
            missing = []
            if not g_cookie: missing.append('闲鱼 Cookie')
            if not a_cookie: missing.append('阿奇索 Cookie')
            if not auth: missing.append('Authorization')
            status_label.config(text=f'缺少: {", ".join(missing)}', foreground=DANGER_COLOR)
            return
        status_label.config(text='正在验证...', foreground=WARNING_COLOR)
        def _check():
            g_cookies = parse_cookies(g_cookie)
            a_cookies = parse_cookies(a_cookie)
            x_ok = validate_xianyu_cookies(g_cookies)
            a_ok = validate_agiso_cookies(a_cookies, auth)
            if x_ok and a_ok:
                status_label.config(text='✓ 闲鱼 Cookie 有效\n✓ 阿奇索 Cookie 有效', foreground=SUCCESS_COLOR)
            else:
                msgs = []
                if not x_ok:
                    msgs.append('✗ 闲鱼 Cookie 无效')
                if not a_ok:
                    msgs.append('✗ 阿奇索 Cookie 无效')
                status_label.config(text='\n'.join(msgs), foreground=DANGER_COLOR)
        threading.Thread(target=_check, daemon=True).start()

    # 检测按钮放在输入区域内
    check_btn = tk.Button(input_frame, text='检测 Cookie 有效性', command=check_cookie_valid,
                          bg='#27292e', fg='white', font=('Microsoft YaHei', 10),
                          relief='flat', padx=16, pady=6, cursor='hand2')
    check_btn.pack(anchor='e', padx=12, pady=(0, 10))

    # 分隔线
    tk.Frame(dialog, bg='#27292e', height=2).pack(fill='x', padx=15, pady=6)

    def add_or_update_account():
        global accounts, current_account_name
        name = name_entry.get().strip()
        g_cookie = goofish_entry.get('1.0', 'end-1c').strip()
        a_cookie = agiso_entry.get('1.0', 'end-1c').strip()
        auth = auth_entry.get().strip()

        if not name or not g_cookie or not a_cookie or not auth:
            messagebox.showerror('错误', '所有字段都必须填写')
            return

        log_message(f'正在验证账号 [{name}]...')
        g_cookies = parse_cookies(g_cookie)
        a_cookies = parse_cookies(a_cookie)

        if not validate_xianyu_cookies(g_cookies):
            messagebox.showerror('错误', '闲鱼 Cookie 验证失败，请检查 Cookie 是否正确')
            return
        if not validate_agiso_cookies(a_cookies, auth):
            messagebox.showerror('错误', '阿奇索 Cookie 验证失败，请检查 Cookie 和 Authorization')
            return

        existing = False
        for i, acc in enumerate(accounts):
            if acc.get('name') == name:
                accounts[i] = {
                    'name': name,
                    'goofish_cookie_str': g_cookie,
                    'agiso_cookie_str': a_cookie,
                    'agiso_authorization': auth,
                    'verified': True
                }
                existing = True
                break

        if not existing:
            accounts.append({
                'name': name,
                'goofish_cookie_str': g_cookie,
                'agiso_cookie_str': a_cookie,
                'agiso_authorization': auth,
                'verified': True
            })

        save_accounts()
        refresh_list()
        log_message(f'账号 [{name}] 已{"更新" if existing else "添加"}并保存')
        messagebox.showinfo('成功', f'账号 [{name}] 已保存')

        # 如果保存的是当前账号，同步更新全局 Cookie
        if name == current_account_name:
            goofish_cookies = parse_cookies(g_cookie)
            agiso_cookies = parse_cookies(a_cookie)
            user_authorization = auth
            log_message(f'当前账号 [{name}] 的 Cookie 已同步更新')

        name_entry.delete(0, 'end')
        goofish_entry.delete('1.0', 'end')
        agiso_entry.delete('1.0', 'end')
        auth_entry.delete(0, 'end')
        status_label.config(text='')

    def delete_selected_account():
        global accounts
        selected = acct_tree.selection()
        if not selected:
            messagebox.showerror('错误', '请先选择一个账号')
            return
        index = int(acct_tree.index(selected[0]))
        name = accounts[index].get('name', '未知')
        if messagebox.askyesno('确认', f'确定要删除账号 [{name}] 吗？'):
            del accounts[index]
            save_accounts()
            refresh_list()
            log_message(f'账号 [{name}] 已删除')
            messagebox.showinfo('成功', f'账号 [{name}] 已删除')

    def switch_selected_account():
        global current_account_name, goofish_cookies, agiso_cookies, user_authorization
        selected = acct_tree.selection()
        if not selected:
            messagebox.showerror('错误', '请先选择一个账号')
            return
        index = int(acct_tree.index(selected[0]))
        acc = accounts[index]

        goofish_cookies = parse_cookies(acc.get('goofish_cookie_str', ''))
        agiso_cookies = parse_cookies(acc.get('agiso_cookie_str', ''))
        user_authorization = acc.get('agiso_authorization', '')
        current_account_name = acc.get('name', '未命名')

        # 同步更新主界面账号名称（兼容旧 tk.Label 和新 CTkLabel）
        try:
            if account_label:
                account_label.config(text=f'当前账号: {current_account_name}')
        except:
            pass
        try:
            if account_name_label:
                account_name_label.configure(text=current_account_name)
        except:
            pass

        log_message(f'已切换到账号 [{current_account_name}]')
        dialog.destroy()
        messagebox.showinfo('成功', f'已切换到账号 [{current_account_name}]')

    # 大按钮 - 放在所有函数定义之后（inner 已在函数开头创建）
    make_btn(inner, '新增账号', add_or_update_account, PRIMARY_COLOR)
    make_btn(inner, '保存账号', add_or_update_account, SUCCESS_COLOR)
    make_btn(inner, '删除账号', delete_selected_account, DANGER_COLOR)
    make_btn(inner, '切换账号', switch_selected_account, WARNING_COLOR)

    tk.Button(inner, text='关闭', command=dialog.destroy, bg='#8E8E93', fg='white',
              font=('Microsoft YaHei', 12, 'bold'), relief='flat',
              padx=8, pady=10, cursor='hand2', width=14).pack(side='right', padx=8)


# ==================== 工具函数 ====================
def get_current_timestamp_milliseconds():
    return int(time.time() * 1000)


def get_md5_hash_string(input_string):
    hash_object = hashlib.md5(input_string.encode('utf-8'))
    return hash_object.hexdigest()


def build_payload(page_number, keyword):
    return {
        'pageNumber': page_number,
        'keyword': keyword,
        'fromFilter': False,
        'rowsPerPage': 30,
        'sortValue': '',
        'sortField': '',
        'customDistance': '',
        'gps': '',
        'propValueStr': '',
        'customGps': '',
        'searchReqFromPage': '',
        'extraFilterValue': '',
        'userPositionJson': '{}'
    }


def generate_sign(data_json, goofish_cookies):
    timestamp = get_current_timestamp_milliseconds()
    app_key = '34839810'
    m_h5_tk = goofish_cookies.get('_m_h5_tk', '')
    token = m_h5_tk.split('_')[0] if '_' in m_h5_tk else m_h5_tk
    sign_string = f"{token}&{timestamp}&{app_key}&{data_json}"
    sign = get_md5_hash_string(sign_string)
    return timestamp, sign


# ==================== 闲鱼搜索（多路径解析） ====================
def fetch_data(keyword):
    global page_number, prices, titles, want_counts, item_ids, ccat_ids, urls, user_nicks, areas

    payload = build_payload(page_number, keyword)
    data_str = json.dumps(payload, separators=(',', ':'), ensure_ascii=False)
    timestamp, sign = generate_sign(data_str, goofish_cookies)
    app_key = '34839810'

    params = {
        'jsv': '2.7.2', 'appKey': app_key, 't': str(timestamp), 'sign': sign,
        'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
        'dataType': 'json', 'timeout': '20000',
        'api': 'mtop.taobao.idlemtopsearch.pc.search',
        'sessionOption': 'AutoLoginOnly',
        'spm_cnt': 'a21ybx.search.0.0', 'spm_pre': 'a21ybx.search.searchInput.0',
        'data': data_str
    }

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
        'Accept': 'application/json',
        'Origin': 'https://www.goofish.com',
        'Referer': 'https://www.goofish.com/',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'Sec-Fetch-Site': 'same-site',
        'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Dest': 'empty',
        'Priority': 'u=1, i',
        'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
    }

    url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idlemtopsearch.pc.search/1.0/'

    try:
        response = http.get(url, params=params, cookies=goofish_cookies,
                            headers=headers)

        log_message(f'搜索响应状态码: {response.status}')
        if response.status != 200:
            log_message(f'搜索失败，状态码: {response.status}')
            messagebox.showerror('错误', f'搜索请求失败，状态码: {response.status}')
            return

        text = response.text
        log_message(f'搜索原始响应: {text[:800]}')

        json_data = response.json()
        result_list = []

        data_obj = json_data.get('data')
        if isinstance(data_obj, dict):
            result_list = data_obj.get('resultList', [])
        elif isinstance(data_obj, list):
            result_list = data_obj

        if not result_list:
            result_list = json_data.get('resultList', [])

        # 检测 Cookie 过期
        ret_list = json_data.get('ret', [])
        if 'FAIL_SYS_TOKEN_EXOIRED' in str(ret_list):
            log_message('❌ Cookie 已过期，请重新添加账号！')
            messagebox.showwarning('Cookie 过期', '闲鱼 Cookie 已过期，请重新添加账号！')
            return

        log_message(f'解析到 resultList 长度: {len(result_list)}')

        new_count = 0
        for item in result_list:
            try:
                if not isinstance(item, dict):
                    continue
                item_data_obj = item.get('data', {})
                if not isinstance(item_data_obj, dict):
                    continue
                item_data = item_data_obj.get('item', {})
                if not isinstance(item_data, dict):
                    continue
                main_data = item_data.get('main', {})
                if not isinstance(main_data, dict):
                    continue
                click_param = main_data.get('clickParam', {})
                if not isinstance(click_param, dict):
                    continue
                args = click_param.get('args', {})
                if not isinstance(args, dict):
                    continue
                ex_content = main_data.get('exContent', {})
                if not isinstance(ex_content, dict):
                    continue
                detail_params = ex_content.get('detailParams', {})
                if not isinstance(detail_params, dict):
                    continue

                price = args.get('price', 'N/A')
                # 原价：从 exContent.oriPrice 提取（格式如 "¥100"）
                ori_price_raw = ex_content.get('oriPrice', '')
                original_price = 0
                if ori_price_raw:
                    ori_price_clean = re.sub(r'[¥￥\s]', '', str(ori_price_raw))
                    try:
                        original_price = float(ori_price_clean)
                    except:
                        original_price = 0
                # 如果没有原价，用活动价
                if original_price == 0:
                    original_price = float(price) if price != 'N/A' else 0
                # 标题：多路径回退
                title = detail_params.get('title', '') or ex_content.get('title', '') or args.get('title', '') or ''
                # 完整描述（用于发布，detail_params.title 包含完整描述文本）
                full_desc = detail_params.get('title', '') or ex_content.get('title', '') or title
                # 卖家：多路径回退
                user_nick = (detail_params.get('userNick', '') or ex_content.get('userNick', '')
                             or ex_content.get('userNickName', '') or item_data.get('userNick', '')
                             or item_data.get('userNickName', '') or '未知')
                area = ex_content.get('area', item_data.get('area', '未知'))

                item_id = args.get('id', '')
                ccat_id = args.get('cCatId', '')

                if FILTER_PUBLISHED.get() and item_id and is_item_published(item_id):
                    continue

                item_url = f'https://www.goofish.com/item?id={item_id}&categoryId={ccat_id}'

                try:
                    formatted_price = float(price) if price != 'N/A' else 0
                except:
                    formatted_price = 0

                want_count = int(args.get('wantNum', 0)) if args.get('wantNum') else 0
                if want_count == 0:
                    # 从 serviceUtParams 解析，格式如 "58人想要"
                    # serviceUtParams 在 clickParam.args 里
                    service_ut_params = args.get('serviceUtParams', '')
                    if isinstance(service_ut_params, str) and service_ut_params:
                        want_match = re.search(r'(\d+)人想要', service_ut_params)
                        if want_match:
                            want_count = int(want_match.group(1))
                    # 备选：从 fishTags 解析
                    if want_count == 0:
                        fish_tags = ex_content.get('fishTags', [])
                        if not isinstance(fish_tags, list):
                            fish_tags = []
                        r3_tag_list = []
                        for tag in fish_tags:
                            if not isinstance(tag, dict):
                                continue
                            tag_list = tag.get('tagList', [])
                            if not isinstance(tag_list, list):
                                continue
                            for t in tag_list:
                                if not isinstance(t, dict):
                                    continue
                                if t.get('r3') == 1:
                                    content = t.get('content', '')
                                    r3_tag_list.append(content)
                        for content in r3_tag_list:
                            if '人想要' in str(content):
                                match = re.search(r'\d+', str(content))
                                if match:
                                    want_count = int(match.group())
                                    break

                prices.append(formatted_price)
                original_prices.append(original_price)  # 采集到的原价
                titles.append(title)
                full_descs.append(full_desc)  # 完整描述（用于发布）
                want_counts.append(want_count)
                item_ids.append(item_id)
                ccat_ids.append(ccat_id)
                urls.append(item_url)
                user_nicks.append(user_nick)
                areas.append(area)

                # 缓存搜索结果的图片 URL（picUrl 主图，详情接口触发风控时回退用）
                pic_url = ex_content.get('picUrl', '') if isinstance(ex_content, dict) else ''
                if pic_url:
                    global_search_img_urls.append([pic_url])
                else:
                    global_search_img_urls.append([])

                new_count += 1
            except Exception as e:
                log_message(f'解析单个商品失败: {str(e)}')
                continue

        if tree:
            display_data_in_tree(tree, prices, titles, want_counts, user_nicks, areas, item_ids)

        log_message(f'搜索关键词 [{keyword}] 第 {page_number} 页，新增 {new_count} 个商品')
        if new_count == 0 and page_number == 1:
            if FILTER_PUBLISHED.get():
                log_message('提示：没有新商品（全部已发布或无结果，可在工具菜单关闭过滤）')
            else:
                log_message('提示：未搜索到商品，可能是 Cookie 已失效或 API 返回为空')

    except Exception as e:
        import traceback
        log_message(f'搜索异常: {str(e)}')
        log_message(f'异常详情: {traceback.format_exc()[-500:]}')
        messagebox.showerror('错误', f'搜索异常: {str(e)}')


def clear_lists():
    global prices, original_prices, titles, full_descs, want_counts, item_ids, ccat_ids, urls, user_nicks, areas
    prices.clear(); original_prices.clear(); titles.clear(); full_descs.clear(); want_counts.clear()
    item_ids.clear(); ccat_ids.clear(); urls.clear()
    user_nicks.clear(); areas.clear()
    if tree:
        for row in tree.get_children():
            tree.delete(row)


def fetch_next_page_data():
    global page_number
    page_number += 1
    entry_keyword = custom_price_entry.get().strip() if custom_price_entry else ''
    if entry_keyword:
        log_message(f'正在加载第 {page_number} 页...')
        def _fetch():
            try:
                fetch_data(entry_keyword)
            except Exception as e:
                log_message(f'翻页异常: {str(e)}')
        threading.Thread(target=_fetch, daemon=True).start()


# ==================== UI 回调 ====================
def open_url(tree_widget, urls_list):
    selected_item = tree_widget.selection()
    if not selected_item:
        messagebox.showerror('错误', '请先选择一行')
        return
    index = int(tree_widget.index(selected_item[0]))
    if index < len(urls_list):
        webbrowser.open(urls_list[index])


def on_right_click(event, tree_widget, urls_list, item_ids_list, ccat_ids_list):
    row = tree_widget.identify_row(event.y)
    if row:
        tree_widget.selection_set(row)
        menu = tk.Menu(tree_widget, tearoff=0)
        menu.add_command(label='查看商品', command=lambda: open_url(tree_widget, urls_list))
        menu.add_separator()
        menu.add_command(label='一键转卖', command=lambda: publish(tree_widget, urls_list, item_ids_list, ccat_ids_list, province_code, city_code, district_code))
        menu.post(event.x_root, event.y_root)


def on_fetch_button_click():
    global page_number
    try:
        clear_lists()
        page_number = 1
        entry_keyword = custom_price_entry.get().strip() if custom_price_entry else ''
        if not entry_keyword:
            log_message('请先输入关键词')
            return
        log_message(f'开始搜索: {entry_keyword}')
        def _search():
            try:
                fetch_data(entry_keyword)
            except Exception as e:
                import traceback
                log_message(f'搜索异常: {str(e)}')
                log_message(traceback.format_exc()[-300:])
        threading.Thread(target=_search, daemon=True).start()
    except Exception as e:
        log_message(f'按钮异常: {str(e)}')


def convert_to_int_or_float(value):
    match = re.search(r'\d+(\.\d+)?', str(value))
    if match:
        number_str = match.group()
        try:
            return int(number_str)
        except ValueError:
            return float(number_str)
    return 'N/A'


def sort_by_want_count(tree_widget, prices_list, titles_list, want_counts_list,
                       user_nicks_list, areas_list, item_ids_list, ccat_ids_list, urls_list):
    global current_sort_column, reverse_sort
    if current_sort_column == 'want_count':
        reverse_sort = not reverse_sort
    else:
        reverse_sort = False
        current_sort_column = 'want_count'
    data_list = list(zip(prices_list, titles_list, want_counts_list,
                         user_nicks_list, areas_list, item_ids_list, ccat_ids_list, urls_list))
    sorted_data = sorted(data_list, key=lambda x: convert_to_int_or_float(x[2]), reverse=reverse_sort)
    for row in tree_widget.get_children():
        tree_widget.delete(row)
    for row in sorted_data:
        tree_widget.insert('', 'end', values=row[:5])


def on_column_click(column, tree_widget, prices_list, titles_list, want_counts_list,
                    user_nicks_list, areas_list, item_ids_list, ccat_ids_list, urls_list):
    if column == '想要人数':
        sort_by_want_count(tree_widget, prices_list, titles_list, want_counts_list,
                           user_nicks_list, areas_list, item_ids_list, ccat_ids_list, urls_list)


def display_data_in_tree(tree_widget, prices_list, titles_list, want_counts_list,
                         user_nicks_list, areas_list, item_ids_list=None):
    def _display():
        for row in tree_widget.get_children():
            tree_widget.delete(row)
        for idx, (price, title, want_count, user_nick, area) in enumerate(zip(prices_list, titles_list,
                                                             want_counts_list, user_nicks_list, areas_list)):
            item_id = item_ids_list[idx] if item_ids_list and idx < len(item_ids_list) else ''
            # 价格格式化：¥100 / 0
            try:
                price_val = float(price) if price else 0
                price_str = f'¥{price_val:g}'
            except:
                price_str = f'¥{price}'
            # 标题：表格显示截断到 40 字（发布时用完整标题）
            title_str = str(title) if title else ''
            if len(title_str) > 40:
                title_str = title_str[:39] + '…'
            # 想要人数格式化
            want_str = f'🔥{want_count}' if want_count else '-'
            # 卖家截断（超过 8 字）
            nick_str = str(user_nick) if user_nick else ''
            if len(nick_str) > 8:
                nick_str = nick_str[:7] + '…'
            # 地区截断（超过 6 字）
            area_str = str(area) if area else ''
            if len(area_str) > 6:
                area_str = area_str[:5] + '…'
            # 隔行变色 tag
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            # 已收藏状态
            fav_str = '⭐' if item_id in published_item_ids else ''
            tree_widget.insert('', 'end', values=(title_str, want_str, price_str, nick_str, area_str, fav_str), tags=(tag,))
    if tree_widget and tree_widget.winfo_exists():
        try:
            tree_widget.after(0, _display)
        except:
            _display()


# ==================== 文件下载 ====================
def download_file(url, filename):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0'
    }
    try:
        data = http.download_file(url, headers=headers, cookies=goofish_cookies)
        parsed_url = urlparse(url)
        save_path = os.path.join(_BASE_DIR, 'downloaded_file', filename)
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        with open(save_path, 'wb') as f:
            f.write(data)
        return save_path
    except Exception as e:
        log_message(f'下载失败: {url}, 错误: {e}')
        return None


# ==================== 上传图片到阿奇索 ====================
def upload_file(file_path):
    global global_image_ids, global_oss_keys, global_agiso_img_urls
    url = 'https://aldsidle.agiso.com/api/GoodsManage/MediaUpload'
    file_name = os.path.basename(file_path)
    try:
        with open(file_path, 'rb') as f:
            file_content = f.read()
        
        # 检测文件类型
        if file_content[:4] == b'\x89PNG':
            content_type = 'image/png'
            if not file_name.endswith('.png'):
                file_name = os.path.splitext(file_name)[0] + '.png'
        elif file_content[:3] == b'\xff\xd8\xff':
            content_type = 'image/jpeg'
            if not file_name.lower().endswith(('.jpg', '.jpeg')):
                file_name = os.path.splitext(file_name)[0] + '.jpg'
        else:
            content_type = 'application/octet-stream'
        
        # 检查文件是否为空
        if len(file_content) < 100:
            log_message(f'图片文件太小 ({len(file_content)} 字节)，可能下载失败: {file_path}')
            return None, None, None
        
        boundary = '----WebKitFormBoundary' + os.urandom(8).hex()
        
        # 构建正确的 multipart/form-data body
        body = (
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="files"; filename="{file_name}"\r\n'
            f'Content-Type: {content_type}\r\n\r\n'
        ).encode('utf-8') + file_content + f'\r\n--{boundary}--\r\n'.encode('utf-8')
        
        headers = {
            'Authorization': user_authorization,
            'Origin': 'https://aldsidle.agiso.com',
            'Referer': 'https://aldsidle.agiso.com/',
            'Accept': 'application/json, text/plain, */*',
            'X-Requested-With': 'XMLHttpRequest',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
            'Content-Type': f'multipart/form-data; boundary={boundary}'
        }
        response = http.post(url, data=body, cookies=agiso_cookies, headers=headers)
        if response.status == 200:
            response_data = response.json()
            data_inner = response_data.get('data', {}).get('data', {})
            if response_data.get('data', {}).get('isSuccess') and data_inner:
                image_id = data_inner.get('imageId', '')
                oss_key = data_inner.get('ossKey', '')
                agiso_img_url = data_inner.get('agisoImgUrl', '')
                global_image_ids.append(image_id)
                global_oss_keys.append(oss_key)
                global_agiso_img_urls.append(agiso_img_url)
                log_message(f'图片上传成功: {file_name}, imageId={image_id}')
                return image_id, oss_key, agiso_img_url
            else:
                log_message(f'图片上传失败: {file_name}, 响应: {response.text}')
        else:
            log_message(f'图片上传失败: {file_name}, 状态码: {response.status}')
    except Exception as e:
        log_message(f'上传异常: {file_path}, 错误: {e}')
    return None, None, None


# ==================== 进度对话框 ====================
class ProgressDialog:
    def __init__(self, parent, width=400, height=200):
        self.top = tk.Toplevel(parent)
        self.top.title('处理中')
        self.top.geometry(f'{width}x{height}')
        self.top.update_idletasks()
        x = (self.top.winfo_screenwidth() // 2) - (width // 2)
        y = (self.top.winfo_screenheight() // 2) - (height // 2)
        self.top.geometry(f'+{x}+{y}')
        self.top.transient(parent)
        self.top.grab_set()

        self.progress_var = tk.IntVar()
        self.status_var = tk.StringVar()
        self.detail_var = tk.StringVar()

        frame = ttk.Frame(self.top)
        frame.pack(fill='both', expand=True, padx=20, pady=20)

        self.status_label = ttk.Label(frame, textvariable=self.status_var, font=('Microsoft YaHei', 10))
        self.status_label.pack(pady=(0, 10))

        self.progressbar = ttk.Progressbar(frame, variable=self.progress_var,
                                           maximum=100, length=300, mode='determinate')
        self.progressbar.pack(fill='x', pady=(0, 10))

        self.detail_label = ttk.Label(frame, textvariable=self.detail_var, font=('Microsoft YaHei', 9))
        self.detail_label.pack()

    def update_progress(self, value, status, detail):
        self.progress_var.set(value)
        self.status_var.set(status)
        self.detail_var.set(detail)
        self.top.update()


def process_images_with_progress(img_urls, progress_dialog):
    process_step(0, img_urls, progress_dialog)


def process_step(step, img_urls, progress_dialog):
    if step >= len(img_urls):
        complete_process(progress_dialog)
        return
    url = img_urls[step]
    progress = int((step / len(img_urls)) * 100)
    progress_dialog.update_progress(
        progress, f'处理中 ({step + 1}/{len(img_urls)})', f'下载图片: {url}'
    )
    file_path = download_file(url, f'image_{step}.png')
    if file_path:
        progress_dialog.update_progress(
            progress + 10, f'处理中 ({step + 1}/{len(img_urls)})',
            f'上传图片: {os.path.basename(file_path)}'
        )
        upload_file(file_path)
        root.after(100, lambda: process_step(step + 1, img_urls, progress_dialog))
    else:
        root.after(100, lambda: process_step(step + 1, img_urls, progress_dialog))


def complete_process(progress_dialog):
    progress_dialog.destroy()
    publish()
    save_good()
    delete_png_files_recursively()


# ==================== 商品详情获取 ====================
def print_selected_row_info(tree_widget, urls_list, item_ids_list, ccat_ids_list):
    selected_item = tree_widget.selection()
    if not selected_item:
        messagebox.showwarning('警告', '请先选择一行')
        return
    item_values = tree_widget.item(selected_item, 'values')
    index = int(tree_widget.index(selected_item[0]))
    item_id = item_ids_list[index]
    ccat_id = ccat_ids_list[index]

    # 随机延迟降低风控
    import random
    time.sleep(random.uniform(2, 5))

    detail_data = {'itemId': item_id}
    detail_data_str = json.dumps(detail_data, separators=(',', ':'))
    timestamp, sign = generate_sign(detail_data_str, goofish_cookies)

    params = {
        'jsv': '2.7.2', 'appKey': '34839810', 't': str(timestamp), 'sign': sign,
        'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
        'dataType': 'json', 'timeout': '20000',
        'api': 'mtop.taobao.idle.pc.detail',
        'sessionOption': 'AutoLoginOnly',
        'dangerouslySetWindvaneParams': '[object Object]',
        'smToken': 'token',
        'queryToken': 'sm',
        'sm': 'sm',
        'spm_cnt': 'a21ybx.item.0.0',
        'data': detail_data_str
    }

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
        'Accept': 'application/json',
        'Origin': 'https://www.goofish.com',
        'Referer': 'https://www.goofish.com/',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Dest': 'empty', 'Priority': 'u=1, i',
        'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'Content-Type': 'application/x-www-form-urlencoded'
    }

    url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/'

    try:
        form_body = f'data={detail_data_str}'
        response = http.post(url, data=form_body, params=params,
                               cookies=goofish_cookies, headers=headers)
        text = response.text

        # 检测风控验证码
        if 'FAIL_SYS_USER_VALIDATE' in text or 'punish' in text:
            log_message('详情接口触发风控验证码，请稍后重试')
            return

        image_compile = re.compile(r'\\"image\\":\\"(.*?)\\"')
        describe_compile = re.compile(r'\\"content\\":\\"(.*?)\\",\\"')

        img_urls = []
        for match in image_compile.finditer(text):
            u = match.group(1)
            if 'img.alicdn.com' in u or 'alicdn.com' in u:
                img_urls.append(u)

        # 备选图片提取
        if not img_urls:
            for pat in [re.compile(r'\\"picUrl\\":\\"(.*?)\\"'),
                        re.compile(r'https?://[^"\\]+\.(?:jpg|jpeg|png|webp|heic)')]:
                for m in pat.finditer(text):
                    u = m.group(1) if m.groups() else m.group(0)
                    if 'alicdn' in u:
                        img_urls.append(u)
                        break
                if img_urls:
                    break

        describes = []
        for match in describe_compile.finditer(text):
            describes.append(match.group(1))

        global_describe.clear()
        global_describe.extend(describes)

        details_text = f'商品 ID: {item_id}\n标题: {item_values[0]}\n价格: {item_values[2]}\n'
        details_text += f'URL: {urls_list[index]}\n'
        details_text += f'图片数量: {len(img_urls)}\n'
        details_text += f'描述: {describes[0] if describes else "无"}\n'

        detail_window = tk.Toplevel(root)
        detail_window.title('商品详情')
        detail_window.geometry('600x400')

        text_widget = tk.Text(detail_window, wrap='word', font=('Microsoft YaHei', 10))
        text_widget.pack(fill='both', expand=True, padx=10, pady=10)
        text_widget.insert('1.0', details_text)
        text_widget.config(state='disabled')

        if img_urls:
            progress_dialog = ProgressDialog(root)
            process_images_with_progress(img_urls, progress_dialog)

    except Exception as e:
        messagebox.showerror('错误', f'获取详情失败: {str(e)}')


# ==================== 收藏商品 ====================
def save_good(tree_widget, item_ids_list):
    selected_item = tree_widget.selection()
    if not selected_item:
        messagebox.showwarning('警告', '请先选择一行')
        return
    index = int(tree_widget.index(selected_item[0]))
    item_id = item_ids_list[index]

    save_data = {'itemId': item_id}
    save_data_str = json.dumps(save_data, separators=(',', ':'))
    timestamp, sign = generate_sign(save_data_str, goofish_cookies)

    params = {
        'jsv': '2.7.2', 'appKey': '34839810', 't': str(timestamp), 'sign': sign,
        'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
        'dataType': 'json', 'timeout': '20000', 'needLoginPC': 'true',
        'api': 'mtop.taobao.idle.collect.item',
        'sessionOption': 'AutoLoginOnly', 'spm_cnt': 'a21ybx.item.0.0'
    }

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
        'Accept': 'application/json',
        'Content-Type': 'application/x-www-form-urlencoded',
        'Origin': 'https://www.goofish.com',
        'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Dest': 'empty', 'Referer': 'https://www.goofish.com/',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'Priority': 'u=1, i',
        'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
    }

    url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idle.collect.item/1.0/'

    try:
        response = http.post(url, params=params, cookies=goofish_cookies,
                             headers=headers, data=save_data_str)
        if response.status == 200:
            log_message(f'收藏成功: {item_id}')
            mark_item_published(item_id)
        else:
            log_message(f'收藏失败: {item_id}, 状态码: {response.status}')
    except Exception as e:
        log_message(f'收藏异常: {item_id}, 错误: {e}')


# ==================== 发布到阿奇索 ====================
def publish(tree_widget, urls_list, item_ids_list, ccat_ids_list,
            province_code, city_code, district_code):
    selected_item = tree_widget.selection()
    if not selected_item:
        messagebox.showwarning('警告', '请先选择一行')
        return

    item_values = tree_widget.item(selected_item, 'values')
    index = int(tree_widget.index(selected_item[0]))
    item_id = item_ids_list[index] if index < len(item_ids_list) else ''

    # 发布前检查已收藏
    if item_id in published_item_ids:
        result = messagebox.askyesno('已收藏提醒',
            f'商品 [{item_id}] 已收藏，请勿重复上架。\n是否继续发布？')
        if not result:
            log_message(f'用户取消发布商品 [{item_id}]')
            return

    # 每次发布前清空全局缓存，避免复用上一个商品的图片/描述
    global_image_ids.clear()
    global_oss_keys.clear()
    global_agiso_img_urls.clear()
    global_describe.clear()

    if not global_image_ids or not global_oss_keys or not global_agiso_img_urls:
        # 随机延迟 2-5 秒，降低风控触发率
        import random
        delay = random.uniform(2, 5)
        log_message(f'等待 {delay:.1f} 秒后获取详情...')
        time.sleep(delay)

        # 自动获取商品详情并下载图片
        log_message('没有图片，自动获取商品详情...')
        detail_data = {'itemId': item_id}
        detail_data_str = json.dumps(detail_data, separators=(',', ':'))
        d_timestamp, d_sign = generate_sign(detail_data_str, goofish_cookies)

        d_params = {
            'jsv': '2.7.2', 'appKey': '34839810', 't': str(d_timestamp), 'sign': d_sign,
            'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
            'dataType': 'json', 'timeout': '20000',
            'api': 'mtop.taobao.idle.pc.detail',
            'sessionOption': 'AutoLoginOnly',
            'dangerouslySetWindvaneParams': '[object Object]',
            'smToken': 'token',
            'queryToken': 'sm',
            'sm': 'sm',
            'spm_cnt': 'a21ybx.item.0.0',
            'data': detail_data_str
        }

        d_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
            'Accept': 'application/json',
            'Origin': 'https://www.goofish.com',
            'Referer': 'https://www.goofish.com/',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
            'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Dest': 'empty', 'Priority': 'u=1, i',
            'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'Content-Type': 'application/x-www-form-urlencoded'
        }

        describes = []  # 提前初始化，风控回退分支也会用到

        d_url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/'
        try:
            # POST + form-urlencoded（绕过风控的关键）
            form_body = f'data={detail_data_str}'
            d_resp = http.post(d_url, data=form_body, params=d_params,
                                  headers=d_headers, cookies=goofish_cookies)
            d_text = d_resp.text

            # 检测风控验证码
            if 'FAIL_SYS_USER_VALIDATE' in d_text or 'punish' in d_text:
                log_message('详情接口触发风控，回退到搜索结果主图')
                # 回退：使用搜索结果缓存的图片
                if global_search_img_urls and index < len(global_search_img_urls):
                    img_urls = global_search_img_urls[index]
                    log_message(f'使用搜索结果主图（{len(img_urls)} 张）')
                else:
                    messagebox.showwarning('无图片', '详情接口触发风控，且搜索结果无缓存图片')
                    return
            else:
                image_compile = re.compile(r'\\"image\\":\\"(.*?)\\"')
                describe_compile = re.compile(r'\\"content\\":\\"(.*?)\\",\\"')

                img_urls = []
                for match in image_compile.finditer(d_text):
                    url = match.group(1)
                    if 'img.alicdn.com' in url or 'alicdn.com' in url:
                        img_urls.append(url)

                # 备选：从 picUrl / mainPic 提取
                if not img_urls:
                    alt_patterns = [
                        re.compile(r'\\"picUrl\\":\\"(.*?)\\"'),
                        re.compile(r'\\"mainPic\\":\\"(.*?)\\"'),
                        re.compile(r'https?://[^"\\]+\.(?:jpg|jpeg|png|webp|heic)'),
                    ]
                    for pat in alt_patterns:
                        for m in pat.finditer(d_text):
                            u = m.group(1) if m.groups() else m.group(0)
                            if 'alicdn' in u or 'img' in u:
                                img_urls.append(u)
                                break
                        if img_urls:
                            break

                if not img_urls:
                    # 详情接口成功但无图片，回退到搜索结果
                    if global_search_img_urls and index < len(global_search_img_urls):
                        img_urls = global_search_img_urls[index]
                        log_message(f'详情无图片，使用搜索结果主图（{len(img_urls)} 张）')
                    else:
                        messagebox.showwarning('无图片', '未找到任何图片')
                        return

                describes = []
                for match in describe_compile.finditer(d_text):
                    describes.append(match.group(1))

            global_describe.clear()
            global_describe.extend(describes)

            log_message(f'找到 {len(img_urls)} 张图片，开始下载并上传...')

            global_image_ids.clear()
            global_oss_keys.clear()
            global_agiso_img_urls.clear()

            upload_success = False
            for idx, img_url in enumerate(img_urls[:5]):
                file_path = download_file(img_url, f'auto_{idx}.png')
                if file_path:
                    result = upload_file(file_path)
                    if result[0]:
                        upload_success = True

            if not upload_success:
                messagebox.showerror('错误', '图片下载或上传失败，请检查网络或Cookie')
                return
        except Exception as e:
            messagebox.showerror('错误', f'获取详情失败: {str(e)}')
            return

    try:
        # 列顺序：标题(0) 想要人数(1) 价格(2) 卖家(3) 地区(4) 已收藏(5)
        price_raw = str(item_values[2]).replace('¥', '').replace('￥', '').strip()
        price = float(price_raw)
    except ValueError:
        messagebox.showerror('错误', f'价格格式不正确: {item_values[2]}')
        return

    img_list = []
    for i in range(len(global_image_ids)):
        img_list.append({
            'imageId': global_image_ids[i],
            'agisoImgUrl': global_agiso_img_urls[i],
            'ossKey': global_oss_keys[i]
        })

    # 正确格式：无 item_param 包装，camelCase，imgList/quantity 在顶层
    # 优先用搜索结果里的完整描述（detailParams.title），没有则用详情接口描述，最后用标题
    desc_text = full_descs[index] if index < len(full_descs) and full_descs[index] else ''
    if not desc_text:
        desc_text = global_describe[0] if global_describe else ''
    if not desc_text:
        desc_text = item_values[0]
    if len(desc_text) < 5:
        desc_text = (desc_text + '测试描述信息')[:5] if desc_text else '测试描述信息'

    # 标题截断到 30 字
    publish_title = item_values[0][:30] if item_values[0] else '未命名商品'

    # 使用采集到的原价，没有则用活动价
    ori_price = original_prices[index] if index < len(original_prices) and original_prices[index] > 0 else int(price)

    # 同步卖家地区到发布地区
    seller_area = areas[index] if index < len(areas) else ''
    publish_province = PROVINCE_CODE_MAP.get(seller_area, province_code) if seller_area else province_code
    publish_city = city_code  # 城市编码暂无映射，用默认

    payload = {
        'itemBizType': 2,
        'categoryId': 50023914,
        'categoryName': '卡券/卡券/虚拟卡（回收专用）/游戏卡',
        'channelCatId': '3cdbae6d47df9251a7f7e02f36b0b49a',
        'desc': desc_text,
        'divisionIdList': [publish_province, publish_city],
        'goodsType': [2],
        'imgList': img_list,
        'itemSkuList': [],
        'logisticsMode': 4,
        'onlyTaskSelf': False,
        'originalPrice': int(ori_price),
        'pvList': [],
        'quantity': 1,
        'reservePrice': int(price) if price else 100,
        'spBizType': '99',
        'stuffStatus': 0,
        'title': publish_title,
        'transportFee': 0,
        'virtual': True,
        'virtualGameGoods': False
    }

    url = 'https://aldsidle.agiso.com/api/GoodsManage/Publish'

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
        'sec-ch-ua-platform': '"Windows"',
        'Authorization': user_authorization,
        'x-front': '1',
        'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
        'sec-ch-ua-mobile': '?0',
        'X-Requested-With': 'XMLHttpRequest',
        'Origin': 'https://aldsidle.agiso.com',
        'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Dest': 'empty', 'Referer': 'https://aldsidle.agiso.com/',
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'Content-Type': 'application/json'
    }

    try:
        response = http.post(url, json_body=payload, cookies=agiso_cookies, headers=headers)
        log_message(f'发布状态码: {response.status}')
        log_message(f'发布响应: {response.text[:500]}')
        if response.status == 200:
            response_data = response.json()
            # 正确的成功判断：业务层 data.isSuccess（不是顶层 succeeded）
            data_obj = response_data.get('data', {})
            is_success = data_obj.get('isSuccess', False)
            if is_success:
                messagebox.showinfo('成功', '商品发布成功！')
                item_id = item_ids_list[index]
                mark_item_published(item_id)
                log_message(f'商品 [{item_id}] 发布成功')
                # 自动收藏该商品（直接用已知 item_id，不依赖选中状态）
                try:
                    save_data = {'itemId': item_id}
                    save_data_str = json.dumps(save_data, separators=(',', ':'))
                    ts, sg = generate_sign(save_data_str, goofish_cookies)
                    fav_params = {
                        'jsv': '2.7.2', 'appKey': '34839810', 't': str(ts), 'sign': sg,
                        'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
                        'dataType': 'json', 'timeout': '20000', 'needLoginPC': 'true',
                        'api': 'mtop.taobao.idle.collect.item',
                        'sessionOption': 'AutoLoginOnly', 'spm_cnt': 'a21ybx.item.0.0',
                        'data': save_data_str
                    }
                    fav_headers = {
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
                        'Accept': 'application/json',
                        'Content-Type': 'application/x-www-form-urlencoded',
                        'Origin': 'https://www.goofish.com',
                        'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'cors',
                        'Sec-Fetch-Dest': 'empty', 'Referer': 'https://www.goofish.com/',
                        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
                        'Priority': 'u=1, i',
                        'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
                        'sec-ch-ua-mobile': '?0',
                        'sec-ch-ua-platform': '"Windows"',
                    }
                    fav_url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idle.collect.item/1.0/'
                    fav_resp = http.post(fav_url, params=fav_params, cookies=goofish_cookies,
                                       headers=fav_headers, data=save_data_str)
                    if fav_resp.status == 200:
                        log_message(f'商品 [{item_id}] 已自动收藏')
                    else:
                        log_message(f'自动收藏失败，状态码: {fav_resp.status}')
                except Exception as e:
                    log_message(f'自动收藏异常: {str(e)}')

                # 发布成功后自动删除下载的图片
                try:
                    downloaded_dir = os.path.join(_BASE_DIR, 'downloaded_file')
                    if os.path.exists(downloaded_dir):
                        for f in os.listdir(downloaded_dir):
                            fp = os.path.join(downloaded_dir, f)
                            if os.path.isfile(fp):
                                os.remove(fp)
                        log_message(f'已清理下载的图片文件')
                except Exception as e:
                    log_message(f'清理图片失败: {str(e)}')
            else:
                error_msg = data_obj.get('errorMsg', '')
                if not error_msg:
                    error_msg = data_obj.get('message', '未知错误')
                messagebox.showerror('错误', f'发布失败: {error_msg}')
                log_message(f'发布失败: {error_msg}')
        else:
            messagebox.showerror('错误', f'发布请求失败，状态码: {response.status}')
    except Exception as e:
        messagebox.showerror('错误', f'发布异常: {str(e)}')


# ==================== 清理 PNG 文件 ====================
def delete_png_files_recursively():
    directory = os.getcwd()
    png_files = glob.glob(os.path.join(directory, '**', '*.png'), recursive=True)
    for file_path in png_files:
        try:
            os.remove(file_path)
        except:
            pass


# ==================== 设置区域码 ====================
def set_region_codes():
    dialog = tk.Toplevel(root)
    dialog.title('设置区域码')
    dialog.geometry('380x500')
    dialog.update_idletasks()
    x = (dialog.winfo_screenwidth() // 2) - (380 // 2)
    y = (dialog.winfo_screenheight() // 2) - (500 // 2)
    dialog.geometry(f'+{x}+{y}')

    frame = ttk.Frame(dialog)
    frame.pack(fill='x', padx=25, pady=15)
    ttk.Label(frame, text='省份代码:', font=('Microsoft YaHei', 10)).pack(side='left')
    province_entry = ttk.Entry(frame, width=20)
    province_entry.pack(side='right', padx=8)
    province_entry.insert(0, '440000')

    frame = ttk.Frame(dialog)
    frame.pack(fill='x', padx=25, pady=15)
    ttk.Label(frame, text='城市代码:', font=('Microsoft YaHei', 10)).pack(side='left')
    city_entry = ttk.Entry(frame, width=20)
    city_entry.pack(side='right', padx=8)
    city_entry.insert(0, '441900')

    frame = ttk.Frame(dialog)
    frame.pack(fill='x', padx=25, pady=15)
    ttk.Label(frame, text='区域代码:', font=('Microsoft YaHei', 10)).pack(side='left')
    district_entry = ttk.Entry(frame, width=20)
    district_entry.pack(side='right', padx=8)
    district_entry.insert(0, '')

    help_text = '区域代码示例：\n440000-441900\n110000-110100-110105\n310000-310100-310115'
    ttk.Label(dialog, text=help_text, justify='left', font=('Microsoft YaHei', 9)).pack(padx=25, pady=15)

    def save_codes():
        global province_code, city_code, district_code
        province_code = province_entry.get().strip()
        city_code = city_entry.get().strip()
        district_code = district_entry.get().strip()
        if len(province_code) != 6 or not province_code.isdigit():
            messagebox.showerror('错误', '省份代码必须是 6 位数字')
            return
        messagebox.showinfo('成功', '区域代码已保存')
        dialog.destroy()

    btn_frame = ttk.Frame(dialog)
    btn_frame.pack(side='bottom', fill='x', padx=25, pady=15)
    ttk.Button(btn_frame, text='保存', command=save_codes).pack(side='left', padx=8)
    ttk.Button(btn_frame, text='关闭', command=dialog.destroy).pack(side='right', padx=8)


# ==================== 全自动批量模式 ====================
def auto_batch_process():
    global auto_batch_running, page_number

    log_message('=== 全自动批量模式开始 ===')
    processed_count = 0
    success_count = 0
    fail_count = 0

    while auto_batch_running:
        current_index = processed_count
        if current_index >= len(item_ids):
            log_message(f'当前页面已处理完毕，尝试加载下一页 (第 {page_number + 1} 页)')
            page_number += 1
            entry_keyword = custom_price_entry.get().strip() if custom_price_entry else ''
            if not entry_keyword:
                log_message('没有关键词，无法加载下一页，批量处理结束')
                break
            fetch_data(entry_keyword)
            time.sleep(2)
            if current_index >= len(item_ids):
                log_message('没有更多商品了，批量处理结束')
                break
            continue

        item_id = item_ids[current_index]
        title = titles[current_index] if current_index < len(titles) else '未知'
        price = prices[current_index] if current_index < len(prices) else 0

        log_message(f'[{processed_count + 1}/{len(item_ids)}] 开始处理: {title} (价格: {price})')

        if FILTER_PUBLISHED.get() and is_item_published(item_id):
            log_message(f'商品 [{item_id}] 已发布，跳过')
            processed_count += 1
            time.sleep(auto_batch_delay)
            continue

        try:
            # 随机延迟降低风控
            import random
            time.sleep(random.uniform(2, 5))

            detail_data = {'itemId': item_id}
            detail_data_str = json.dumps(detail_data, separators=(',', ':'))
            timestamp, sign = generate_sign(detail_data_str, goofish_cookies)

            params = {
                'jsv': '2.7.2', 'appKey': '34839810', 't': str(timestamp), 'sign': sign,
                'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
                'dataType': 'json', 'timeout': '20000',
                'api': 'mtop.taobao.idle.pc.detail',
                'sessionOption': 'AutoLoginOnly',
                'dangerouslySetWindvaneParams': '[object Object]',
                'smToken': 'token',
                'queryToken': 'sm',
                'sm': 'sm',
                'spm_cnt': 'a21ybx.item.0.0',
                'data': detail_data_str
            }

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
                'Accept': 'application/json',
                'Origin': 'https://www.goofish.com',
                'Referer': 'https://www.goofish.com/',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
                'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Dest': 'empty', 'Priority': 'u=1, i',
                'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'Content-Type': 'application/x-www-form-urlencoded'
            }

            url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/'
            form_body = f'data={detail_data_str}'
            response = http.post(url, data=form_body, params=params,
                                     cookies=goofish_cookies, headers=headers)
            text = response.text

            # 检测风控验证码
            if 'FAIL_SYS_USER_VALIDATE' in text or 'punish' in text:
                log_message(f'商品 [{item_id}] 详情触发风控验证码，跳过')
                processed_count += 1
                time.sleep(auto_batch_delay)
                continue

            image_compile = re.compile(r'\\"image\\":\\"(.*?)\\"')
            describe_compile = re.compile(r'\\"content\\":\\"(.*?)\\",\\"')

            img_urls = []
            for match in image_compile.finditer(text):
                u = match.group(1)
                if 'img.alicdn.com' in u or 'alicdn.com' in u:
                    img_urls.append(u)

            # 备选图片提取
            if not img_urls:
                for pat in [re.compile(r'\\"picUrl\\":\\"(.*?)\\"'),
                            re.compile(r'https?://[^"\\]+\.(?:jpg|jpeg|png|webp|heic)')]:
                    for m in pat.finditer(text):
                        u = m.group(1) if m.groups() else m.group(0)
                        if 'alicdn' in u:
                            img_urls.append(u)
                            break
                    if img_urls:
                        break

            describes = []
            for match in describe_compile.finditer(text):
                describes.append(match.group(1))

            global_describe.clear()
            global_describe.extend(describes)

            log_message(f'商品 [{item_id}] 找到 {len(img_urls)} 张图片')

            if not img_urls:
                log_message(f'商品 [{item_id}] 没有图片，跳过')
                processed_count += 1
                time.sleep(auto_batch_delay)
                continue

            global_image_ids.clear()
            global_oss_keys.clear()
            global_agiso_img_urls.clear()

            upload_success = False
            for idx, img_url in enumerate(img_urls[:5]):
                file_path = download_file(img_url, f'batch_{current_index}_{idx}.png')
                if file_path:
                    result = upload_file(file_path)
                    if result[0]:
                        upload_success = True

            if not upload_success:
                log_message(f'商品 [{item_id}] 图片上传失败，跳过')
                processed_count += 1
                time.sleep(auto_batch_delay)
                continue

            try:
                price_val = float(price) if price else 0
            except:
                price_val = 0

            img_list = []
            for i in range(len(global_image_ids)):
                img_list.append({
                    'imageId': global_image_ids[i],
                    'agisoImgUrl': global_agiso_img_urls[i],
                    'ossKey': global_oss_keys[i]
                })

            # 正确格式：无 item_param 包装，camelCase，imgList/quantity 在顶层
            # 优先用搜索结果里的完整描述
            desc_text = full_descs[current_index] if current_index < len(full_descs) and full_descs[current_index] else ''
            if not desc_text:
                desc_text = global_describe[0] if global_describe else ''
            if not desc_text:
                desc_text = title
            if len(desc_text) < 5:
                desc_text = (desc_text + '测试描述信息')[:5] if desc_text else '测试描述信息'

            # 标题截断到 30 字
            batch_title = title[:30] if title else '未命名商品'

            # 使用采集到的原价
            batch_ori_price = original_prices[current_index] if current_index < len(original_prices) and original_prices[current_index] > 0 else int(price_val)

            publish_payload = {
                'itemBizType': 2,
                'categoryId': 50023914,
                'categoryName': '卡券/卡券/虚拟卡（回收专用）/游戏卡',
                'channelCatId': '3cdbae6d47df9251a7f7e02f36b0b49a',
                'desc': desc_text,
                'divisionIdList': [PROVINCE_CODE_MAP.get(areas[current_index], province_code) if current_index < len(areas) and areas[current_index] else province_code, city_code],
                'goodsType': [2],
                'imgList': img_list,
                'itemSkuList': [],
                'logisticsMode': 4,
                'onlyTaskSelf': False,
                'originalPrice': int(batch_ori_price),
                'pvList': [],
                'quantity': 1,
                'reservePrice': int(price_val) if price_val else 100,
                'spBizType': '99',
                'stuffStatus': 0,
                'title': batch_title,
                'transportFee': 0,
                'virtual': True,
                'virtualGameGoods': False
            }

            publish_url = 'https://aldsidle.agiso.com/api/GoodsManage/Publish'

            publish_headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
                'sec-ch-ua-platform': '"Windows"',
                'Authorization': user_authorization,
                'x-front': '1',
                'sec-ch-ua': '"Microsoft Edge";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
                'sec-ch-ua-mobile': '?0',
                'X-Requested-With': 'XMLHttpRequest',
                'Origin': 'https://aldsidle.agiso.com',
                'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Dest': 'empty', 'Referer': 'https://aldsidle.agiso.com/',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
                'Content-Type': 'application/json'
            }

            pub_response = http.post(publish_url, json_body=publish_payload,
                                     cookies=agiso_cookies, headers=publish_headers)

            if pub_response.status == 200:
                pub_data = pub_response.json()
                if pub_data.get('data', {}).get('succeeded'):
                    success_count += 1
                    mark_item_published(item_id)
                    log_message(f'✅ 商品 [{item_id}] 发布成功: {title}')
                else:
                    fail_count += 1
                    error_msg = pub_data.get('message', '未知错误')
                    log_message(f'❌ 商品 [{item_id}] 发布失败: {error_msg}')
            else:
                fail_count += 1
                log_message(f'❌ 商品 [{item_id}] 发布请求失败，状态码: {pub_response.status}')

        except Exception as e:
            fail_count += 1
            log_message(f'❌ 商品 [{item_id}] 处理异常: {str(e)}')

        processed_count += 1

        if auto_batch_running:
            time.sleep(auto_batch_delay)

    auto_batch_running = False
    log_message(f'=== 全自动批量模式结束 ===')
    log_message(f'共处理: {processed_count}, 成功: {success_count}, 失败: {fail_count}')
    if root:
        root.after(0, lambda: auto_batch_btn.config(text='开始全自动批量'))


# ==================== 主程序 ====================
def main():
    global goofish_cookies, agiso_cookies, user_authorization, custom_price_entry, root
    global account_name_label
    global province_code, city_code, district_code, tree, current_account_name, log_text, account_label
    global FILTER_PUBLISHED

    # ===== 单实例检测：防止重复运行 =====
    import ctypes
    mutex_name = 'Global\\XianyuZhuanMaiAssistant_SingleInstance'
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, mutex_name)
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        from tkinter import messagebox as mb
        mb.showwarning('提示', '闲鱼转卖助手已在运行中，请勿重复启动！')
        return

    province_code = '440000'
    city_code = '441900'
    district_code = ''

    load_settings()
    load_published_items()
    load_accounts()

    # 如果有保存的账号，自动选择时间戳最新的有效账号
    if accounts:
        # 按 _m_h5_tk 时间戳排序，选最新的
        def get_cookie_ts(acc):
            cookie = acc.get('goofish_cookie_str', '')
            for item in cookie.split('; '):
                if '_m_h5_tk' in item:
                    parts = item.split('=', 1)
                    if len(parts) > 1 and '_' in parts[1]:
                        try:
                            return int(parts[1].split('_')[1])
                        except:
                            pass
            return 0
        accounts.sort(key=get_cookie_ts, reverse=True)
        acc = accounts[0]
        current_account_name = acc.get('name', '默认账号')
        goofish_cookies = parse_cookies(acc.get('goofish_cookie_str', ''))
        agiso_cookies = parse_cookies(acc.get('agiso_cookie_str', ''))
        user_authorization = acc.get('agiso_authorization', '')

        x_ok = validate_xianyu_cookies(goofish_cookies)
        a_ok = validate_agiso_cookies(agiso_cookies, user_authorization)

        if not x_ok or not a_ok:
            log_message('保存的账号 Cookie 已失效，请重新添加')
            # 仍然进入主界面，让用户在左上角添加新账号
        else:
            log_message(f'账号 [{current_account_name}] 自动验证通过')

    import customtkinter as ctk
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    root = ctk.CTk()
    root.title('闲鱼转卖助手 by我不是梵高 V1.0')
    root.geometry('1300x800')
    root.minsize(1000, 600)
    root.configure(fg_color='#1b1c1e')
    root.attributes('-topmost', False)

    # 窗口居中
    def center_window():
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        ww = root.winfo_width()
        wh = root.winfo_height()
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        root.geometry(f'+{x}+{y}')
    root.after_idle(center_window)

    FILTER_PUBLISHED = tk.BooleanVar(value=True)

    # ===== 菜单栏（深色主题） =====
    menubar = tk.Menu(root, bg='#1b1c1e', fg='#f7f8f8', activebackground='#5e6ad2',
                      activeforeground='white', borderwidth=0, relief='flat')
    root.config(menu=menubar)

    account_menu = tk.Menu(menubar, tearoff=0, bg='#1b1c1e', fg='#f7f8f8',
                          activebackground='#5e6ad2', activeforeground='white')
    account_menu.add_command(label='添加账户', command=open_account_manager)
    account_menu.add_command(label='账号管理', command=open_account_manager)
    account_menu.add_separator()
    account_menu.add_command(label='退出', command=lambda: (root.destroy(), os._exit(0)))
    menubar.add_cascade(label='  账户  ', menu=account_menu)

    tool_menu = tk.Menu(menubar, tearoff=0, bg='#1b1c1e', fg='#f7f8f8',
                       activebackground='#5e6ad2', activeforeground='white')
    tool_menu.add_command(label='设置区域码', command=set_region_codes)
    tool_menu.add_separator()
    tool_menu.add_checkbutton(label='过滤已发布商品', variable=FILTER_PUBLISHED,
                              command=lambda: log_message(f'已发布过滤: {"开" if FILTER_PUBLISHED.get() else "关"}'))
    tool_menu.add_command(label='清理已发布记录', command=lambda: (
        published_item_ids.clear(), save_published_items(), log_message('已清理')))
    tool_menu.add_separator()
    # 详情页接口检测
    def check_detail_api():
        """检测详情页接口是否可用"""
        log_message('正在检测详情页接口...')
        def _check():
            try:
                test_item_id = item_ids[0] if item_ids else ''
                if not test_item_id:
                    log_message('请先搜索商品')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showwarning('提示', '请先搜索商品'))
                    return
                detail_data = {'itemId': test_item_id}
                detail_data_str = json.dumps(detail_data, separators=(',', ':'))
                ts, sg = generate_sign(detail_data_str, goofish_cookies)
                d_params = {
                    'jsv': '2.7.2', 'appKey': '34839810', 't': str(ts), 'sign': sg,
                    'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
                    'dataType': 'json', 'timeout': '20000',
                    'api': 'mtop.taobao.idle.pc.detail',
                    'sessionOption': 'AutoLoginOnly',
                    'dangerouslySetWindvaneParams': '[object Object]',
                    'smToken': 'token', 'queryToken': 'sm', 'sm': 'sm',
                    'spm_cnt': 'a21ybx.item.0.0',
                    'data': detail_data_str
                }
                d_headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
                    'Accept': 'application/json',
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Origin': 'https://www.goofish.com',
                    'Referer': 'https://www.goofish.com/',
                }
                d_url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/'
                resp = http.post(d_url, data=f'data={detail_data_str}', params=d_params,
                               headers=d_headers, cookies=goofish_cookies)
                if 'FAIL_SYS_USER_VALIDATE' in resp.text or 'punish' in resp.text:
                    log_message('详情页接口：触发风控，不可用')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showwarning('详情页接口', '触发风控，接口不可用'))
                elif 'image' in resp.text:
                    log_message('详情页接口：正常，可用')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showinfo('详情页接口', '接口正常，可用'))
                else:
                    log_message(f'详情页接口：未知响应 {resp.text[:100]}')
            except Exception as e:
                log_message(f'详情页接口检测异常: {e}')
        threading.Thread(target=_check, daemon=True).start()

    tool_menu.add_command(label='🔍 详情页接口检测', command=check_detail_api)

    # 详情页接口刷新
    def refresh_detail_api():
        """刷新详情页接口：重新请求详情接口，刷新风控状态"""
        log_message('正在刷新详情页接口...')
        def _refresh():
            try:
                test_item_id = item_ids[0] if item_ids else ''
                if not test_item_id:
                    log_message('请先搜索商品')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showwarning('提示', '请先搜索商品'))
                    return
                detail_data = {'itemId': test_item_id}
                detail_data_str = json.dumps(detail_data, separators=(',', ':'))
                ts, sg = generate_sign(detail_data_str, goofish_cookies)
                d_params = {
                    'jsv': '2.7.2', 'appKey': '34839810', 't': str(ts), 'sign': sg,
                    'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
                    'dataType': 'json', 'timeout': '20000',
                    'api': 'mtop.taobao.idle.pc.detail',
                    'sessionOption': 'AutoLoginOnly',
                    'dangerouslySetWindvaneParams': '[object Object]',
                    'smToken': 'token', 'queryToken': 'sm', 'sm': 'sm',
                    'spm_cnt': 'a21ybx.item.0.0',
                    'data': detail_data_str
                }
                d_headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
                    'Accept': 'application/json',
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Origin': 'https://www.goofish.com',
                    'Referer': 'https://www.goofish.com/',
                }
                d_url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/'
                resp = http.post(d_url, data=f'data={detail_data_str}', params=d_params,
                               headers=d_headers, cookies=goofish_cookies)
                if 'FAIL_SYS_USER_VALIDATE' in resp.text or 'punish' in resp.text:
                    log_message('详情页接口刷新：仍然触发风控')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showwarning('刷新失败', '详情页接口仍然触发风控，请稍后再试'))
                elif 'image' in resp.text:
                    log_message('详情页接口刷新：成功！接口可用')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showinfo('刷新成功', '详情页接口已刷新，可用'))
                else:
                    log_message(f'详情页接口刷新：未知响应 {resp.text[:100]}')
            except Exception as e:
                log_message(f'详情页接口刷新异常: {e}')
        threading.Thread(target=_refresh, daemon=True).start()

    tool_menu.add_command(label='🔄 详情页接口刷新', command=refresh_detail_api)

    # 闲鱼Cookie检测
    def check_goofish_cookie():
        """检测当前闲鱼Cookie是否有效"""
        log_message('正在检测闲鱼Cookie...')
        def _check():
            if validate_xianyu_cookies(goofish_cookies):
                log_message('闲鱼Cookie：有效')
                from tkinter import messagebox as mb
                root.after(0, lambda: mb.showinfo('Cookie检测', '闲鱼Cookie有效'))
            else:
                log_message('闲鱼Cookie：无效或已过期')
                from tkinter import messagebox as mb
                root.after(0, lambda: mb.showwarning('Cookie检测', '闲鱼Cookie无效或已过期，请重新添加'))
        threading.Thread(target=_check, daemon=True).start()

    tool_menu.add_command(label='🔑 闲鱼Cookie检测', command=check_goofish_cookie)
    tool_menu.add_separator()
    tool_menu.add_command(label='保存配置', command=save_settings)
    menubar.add_cascade(label='  工具  ', menu=tool_menu)

    # ===== 主容器 =====
    main_frame = ctk.CTkFrame(root, fg_color='#1b1c1e')
    main_frame.pack(fill='both', expand=True, padx=0, pady=0)

    # ===== 左侧栏 =====
    left_panel = ctk.CTkFrame(main_frame, fg_color=None, width=300)
    left_panel.pack(side='left', fill='y', padx=(0, 0), pady=0)
    left_panel.pack_propagate(False)

    # 软件名称 + 联系方式
    ctk.CTkLabel(left_panel, text='⚡ 闲鱼转卖助手', font=('Microsoft YaHei', 18, 'bold'),
                 text_color='#5e6ad2').pack(anchor='w', padx=24, pady=(24, 2))
    ctk.CTkLabel(left_panel, text='by 我不是梵高', font=('Microsoft YaHei', 10),
                 text_color='#74747b').pack(anchor='w', padx=24, pady=(0, 8))
    ctk.CTkFrame(left_panel, fg_color='#27292e', height=1).pack(fill='x', padx=24, pady=(0, 8))
    ctk.CTkLabel(left_panel, text='💬 微信: Ping_200Ok', font=('Microsoft YaHei', 12),
                 text_color='#a0a0a7').pack(anchor='w', padx=24, pady=(0, 2))
    ctk.CTkLabel(left_panel, text='🐧 QQ: 1823127181', font=('Microsoft YaHei', 12),
                 text_color='#a0a0a7').pack(anchor='w', padx=24, pady=(0, 16))

    # 当前账号
    account_frame = ctk.CTkFrame(left_panel, fg_color=ctk.ThemeManager.theme["CTkFrame"]["fg_color"],
                                 corner_radius=12)
    account_frame.pack(fill='x', padx=20, pady=(0, 20))

    ctk.CTkLabel(account_frame, text='当前账号', font=('Microsoft YaHei', 10),
                 text_color='gray').pack(anchor='w', padx=20, pady=(16, 4))

    account_name_label = ctk.CTkLabel(account_frame, text=current_account_name or '未添加',
                                      font=('Microsoft YaHei', 14, 'bold'))
    account_name_label.pack(anchor='w', padx=20, pady=(0, 16))

    # 按钮
    ctk.CTkButton(left_panel, text='添加账户', command=open_account_manager,
                   font=('Microsoft YaHei', 13), height=40).pack(fill='x', padx=20, pady=(0, 8))

    ctk.CTkButton(left_panel, text='切换账户', command=open_account_manager,
                   font=('Microsoft YaHei', 13), height=40).pack(fill='x', padx=20, pady=(0, 24))

    # 搜索区
    ctk.CTkLabel(left_panel, text='商品搜索', font=('Microsoft YaHei', 13, 'bold'),
                 text_color='gray').pack(anchor='w', padx=24, pady=(8, 8))

    custom_price_entry = ctk.CTkEntry(left_panel, placeholder_text='输入关键词...',
                                       font=('Microsoft YaHei', 12), height=40, corner_radius=10)
    custom_price_entry.pack(fill='x', padx=20, pady=(0, 8))

    search_btn_frame = ctk.CTkFrame(left_panel, fg_color='transparent')
    search_btn_frame.pack(fill='x', padx=20, pady=(0, 8))

    ctk.CTkButton(search_btn_frame, text='搜索', command=on_fetch_button_click,
                  font=('Microsoft YaHei', 13), height=40, corner_radius=10).pack(
                      side='left', fill='x', expand=True, padx=(0, 6))

    ctk.CTkButton(search_btn_frame, text='下一页', command=fetch_next_page_data,
                  font=('Microsoft YaHei', 13), height=40, corner_radius=10).pack(
                      side='left', fill='x', expand=True, padx=(6, 0))

    # 接口刷新按钮
    def refresh_api():
        """刷新接口：重新验证 Cookie 并测试搜索接口"""
        log_message('正在刷新接口...')
        def _refresh():
            try:
                # 重新验证当前账号 Cookie
                if not validate_xianyu_cookies(goofish_cookies):
                    log_message('Cookie 已失效，请重新添加账号')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showwarning('Cookie 失效', '当前账号 Cookie 已失效，请重新添加'))
                    return

                # 测试搜索接口
                test_keyword = '空调'
                payload = build_payload(1, test_keyword)
                data_str = json.dumps(payload, separators=(',', ':'), ensure_ascii=False)
                timestamp, sign = generate_sign(data_str, goofish_cookies)

                params = {
                    'jsv': '2.7.2', 'appKey': '34839810', 't': str(timestamp), 'sign': sign,
                    'v': '1.0', 'type': 'originaljson', 'accountSite': 'xianyu',
                    'dataType': 'json', 'timeout': '20000',
                    'api': 'mtop.taobao.idlemtopsearch.pc.search',
                    'sessionOption': 'AutoLoginOnly',
                    'spm_cnt': 'a21ybx.search.0.0', 'spm_pre': 'a21ybx.search.searchInput.0',
                    'data': data_str
                }

                headers_ref = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0',
                    'Accept': 'application/json',
                    'Origin': 'https://www.goofish.com',
                    'Referer': 'https://www.goofish.com/',
                    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
                    'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'cors',
                    'Sec-Fetch-Dest': 'empty', 'Priority': 'u=1, i',
                    'sec-ch-ua': '"Chromium";v="158", "Not.A/Brand";v="24", "Microsoft Edge";v="158"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Windows"',
                }

                url = 'https://h5api.m.goofish.com/h5/mtop.taobao.idlemtopsearch.pc.search/1.0/'
                resp = http.get(url, params=params, headers=headers_ref, cookies=goofish_cookies)
                j = resp.json()
                ret = j.get('ret', [])

                if 'SUCCESS' in str(ret):
                    data_obj = j.get('data', {})
                    result_list = data_obj.get('resultList', []) if isinstance(data_obj, dict) else []
                    log_message(f'接口刷新成功！搜索接口正常，返回 {len(result_list)} 个商品')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showinfo('成功', f'接口刷新成功！\n搜索接口正常，返回 {len(result_list)} 个商品'))
                elif 'TOKEN_EXOIRED' in str(ret):
                    log_message('Token 已过期，请重新添加账号')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showwarning('Token 过期', 'Cookie Token 已过期，请重新添加账号'))
                elif 'USER_VALIDATE' in str(ret):
                    log_message('触发风控验证码，请稍后再试')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showwarning('风控', '触发闲鱼风控验证码，请稍后再试'))
                else:
                    log_message(f'接口检测失败: {ret}')
                    from tkinter import messagebox as mb
                    root.after(0, lambda: mb.showerror('失败', f'接口检测失败: {ret}'))
            except Exception as e:
                log_message(f'接口刷新异常: {str(e)}')
                from tkinter import messagebox as mb
                root.after(0, lambda: mb.showerror('异常', f'接口刷新异常: {str(e)}'))

        threading.Thread(target=_refresh, daemon=True).start()

    refresh_frame = ctk.CTkFrame(left_panel, fg_color='transparent')
    refresh_frame.pack(fill='x', padx=20, pady=(0, 20))

    ctk.CTkButton(refresh_frame, text='🔄 接口刷新', command=refresh_api,
                  font=('Microsoft YaHei', 12), height=36, corner_radius=10,
                  fg_color='#27292e').pack(fill='x')

    # ===== 右侧内容区 =====
    right_panel = ctk.CTkFrame(main_frame, fg_color='#1b1c1e')
    right_panel.pack(side='right', fill='both', expand=True)

    # 表格
    tree_frame = ctk.CTkFrame(right_panel, fg_color='#1b1c1e', corner_radius=12)
    tree_frame.pack(fill='both', expand=True, padx=20, pady=(20, 8))

    # 表格标题栏
    ctk.CTkLabel(tree_frame, text='📦 商品列表', font=('Microsoft YaHei', 13, 'bold'),
                 text_color='#5e6ad2').pack(anchor='w', padx=16, pady=(12, 6))

    tree_container = ctk.CTkFrame(tree_frame, fg_color='#222326', corner_radius=8)
    tree_container.pack(fill='both', expand=True, padx=12, pady=(0, 12))

    columns = ('title', 'want_count', 'price', 'user_nick', 'area', 'is_fav')
    # Linear 风格表格样式（深色表头 + 深色滚动区）
    ttk_style = ttk.Style()
    ttk_style.configure('Custom.Treeview',
                        background='#222326', foreground='#f7f8f8',
                        fieldbackground='#222326', rowheight=30,
                        borderwidth=0, font=('Microsoft YaHei', 10))
    ttk_style.configure('Custom.Treeview.Heading',
                        background='#27292e', foreground='#a0a0a7',
                        font=('Microsoft YaHei', 10, 'bold'),
                        relief='flat', borderwidth=0)
    ttk_style.map('Custom.Treeview',
                  background=[('selected', '#353742')],
                  foreground=[('selected', '#f7f8f8')])
    # 滚动条也深色
    ttk_style.configure('Custom.Vertical.TScrollbar',
                        background='#27292e', troughcolor='#222326',
                        borderwidth=0, arrowcolor='#a0a0a7')
    tree = ttk.Treeview(tree_container, columns=columns, show='headings',
                        style='Custom.Treeview')

    tree.heading('title', text='📝 标题', anchor='w')
    tree.heading('want_count', text='🔥 想要人数',
                 command=lambda: on_column_click('想要人数', tree, prices, titles, want_counts,
                                                user_nicks, areas, item_ids, ccat_ids, urls))
    tree.heading('price', text='💰 价格', anchor='center')
    tree.heading('user_nick', text='👤 卖家', anchor='w')
    tree.heading('area', text='📍 地区', anchor='w')
    tree.heading('is_fav', text='⭐ 已收藏', anchor='center')

    tree.column('title', width=450, anchor='w', stretch=True)
    tree.column('want_count', width=100, anchor='center', stretch=False)
    tree.column('price', width=90, anchor='center', stretch=False)
    tree.column('user_nick', width=100, anchor='w', stretch=False)
    tree.column('area', width=80, anchor='w', stretch=False)
    tree.column('is_fav', width=70, anchor='center', stretch=False)

    tree_scrollbar = ttk.Scrollbar(tree_container, orient='vertical', command=tree.yview,
                                  style='Custom.Vertical.TScrollbar')
    tree_scrollbar.pack(side='right', fill='y')
    tree.configure(yscrollcommand=tree_scrollbar.set)
    # 隔行变色（Linear 风格）
    tree.tag_configure('evenrow', background='#222326')
    tree.tag_configure('oddrow', background='#27292e')
    tree.pack(fill='both', expand=True)

    # 自适应行数
    def adjust_layout(event=None):
        try:
            avail_h = right_panel.winfo_height()
            if avail_h > 100:
                rows = max(8, min(30, (avail_h - 280) // 30))
                tree.configure(height=rows)
        except:
            pass
    root.bind('<Configure>', lambda e: root.after_idle(adjust_layout))
    root.after_idle(adjust_layout)

    # 滚动自动加载（防抖）
    auto_loading = [False]
    def on_tree_scroll(*args):
        tree.yview(*args)
        if tree.yview()[1] >= 0.95 and not auto_loading[0]:
            entry_keyword = custom_price_entry.get().strip() if custom_price_entry else ''
            if entry_keyword:
                auto_loading[0] = True
                def _load_next():
                    fetch_next_page_data()
                    auto_loading[0] = False
                threading.Thread(target=_load_next, daemon=True).start()
    tree_scrollbar.configure(command=on_tree_scroll)

    # 详情面板
    details_frame = ctk.CTkFrame(right_panel, fg_color=None, corner_radius=12)
    details_frame.pack(fill='x', padx=20, pady=(0, 8))

    details_scrollbar = ttk.Scrollbar(details_frame)
    details_scrollbar.pack(side='right', fill='y', padx=(0, 6), pady=10)

    details_text = ctk.CTkTextbox(details_frame, font=('Microsoft YaHei', 10),
                                   height=64, corner_radius=10)
    details_text.pack(fill='both', expand=True, padx=(10, 4), pady=10)
    details_scrollbar.configure(command=details_text.yview)

    # 动作按钮栏
    action_frame = ctk.CTkFrame(right_panel, fg_color='transparent')
    action_frame.pack(fill='x', padx=20, pady=(0, 20))

    def show_item_details(event):
        print_selected_row_info(tree, urls, item_ids, ccat_ids)

    def on_right_click_wrapper(event):
        on_right_click(event, tree, urls, item_ids, ccat_ids)

    tree.bind('<Button-3>', on_right_click_wrapper)

    # 左侧按钮
    ctk.CTkButton(action_frame, text='⚙ 设置区域码', command=set_region_codes,
                   font=('Microsoft YaHei', 11), height=36, corner_radius=8,
                   fg_color='#27292e', text_color='#a0a0a7').pack(side='left', padx=(0, 8))

    # 右侧按钮
    def do_publish():
        publish(tree, urls, item_ids, ccat_ids, province_code, city_code, district_code)
    ctk.CTkButton(action_frame, text='🚀 发布到闲鱼', command=do_publish,
                  font=('Microsoft YaHei', 13, 'bold'), height=36, corner_radius=8,
                  fg_color='#5e6ad2').pack(side='right', padx=(8, 0))

    def do_save_good():
        save_good(tree, item_ids)
    ctk.CTkButton(action_frame, text='⭐ 收藏商品', command=do_save_good,
                  font=('Microsoft YaHei', 12), height=36, corner_radius=8,
                  fg_color='#27292e', text_color='#f7f8f8').pack(side='right', padx=(8, 0))

    # 全自动批量按钮
    def toggle_auto_batch():
        global auto_batch_running, auto_batch_thread, auto_batch_btn
        if auto_batch_running:
            auto_batch_running = False
            auto_batch_btn.configure(text='▶ 开始全自动批量', fg_color='#27292e', text_color='#f7f8f8')
            log_message('全自动批量模式已停止')
        else:
            if not urls:
                from tkinter import messagebox as mb
                mb.showwarning('警告', '请先搜索商品')
                return
            auto_batch_running = True
            auto_batch_btn.configure(text='⏹ 停止全自动批量', fg_color='#FF453A')
            log_message('全自动批量模式已启动...')
            auto_batch_thread = threading.Thread(target=auto_batch_process, daemon=True)
            auto_batch_thread.start()

    auto_batch_btn = ctk.CTkButton(action_frame, text='▶ 开始全自动批量', command=toggle_auto_batch,
                                    font=('Microsoft YaHei', 12), height=36, corner_radius=8,
                                    fg_color='#27292e', text_color='#f7f8f8')
    auto_batch_btn.pack(side='right', padx=(8, 0))

    # 日志面板
    log_frame = ctk.CTkFrame(root, fg_color=None, height=120)
    log_frame.pack(side='bottom', fill='x', padx=0, pady=(0, 0))

    log_scrollbar = ttk.Scrollbar(log_frame)
    log_scrollbar.pack(side='right', fill='y', padx=(0, 6), pady=6)

    log_text = ctk.CTkTextbox(log_frame, font=('Consolas', 9), height=90, corner_radius=10)
    log_text.pack(fill='both', expand=True, padx=(16, 4), pady=6)
    log_scrollbar.configure(command=log_text.yview)

    def on_closing():
        root.destroy()
        os._exit(0)

    root.protocol('WM_DELETE_WINDOW', on_closing)
    root.mainloop()


def get_and_validate_cookies():
    """保留以防其他地方调用，主流程现在直接在 main 中处理"""
    global goofish_cookies, agiso_cookies, user_authorization, current_account_name

    if accounts:
        acc = accounts[0]
        current_account_name = acc.get('name', '默认账号')
        goofish_cookies = parse_cookies(acc.get('goofish_cookie_str', ''))
        agiso_cookies = parse_cookies(acc.get('agiso_cookie_str', ''))
        user_authorization = acc.get('agiso_authorization', '')
        return goofish_cookies, agiso_cookies, user_authorization

    return None, None, None


if __name__ == '__main__':
    main()
