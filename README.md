# 闲鱼转卖助手 V1.0

> **作者**：我不是梵高
> **联系**：微信 Ping_200Ok / QQ 1823127181
> **声明**：此软件为免费软件，请勿非法交易以及付费

## 软件截图

![主界面](软件图/主界面.png)

![账号管理](软件图/账号管理.png)

![海报](海报.jpg)

## 功能

闲鱼商品采集 + 一键发布工具。

- 搜索闲鱼商品，自动采集标题、价格、原价、想要人数、卖家、地区
- 一键发布到闲鱼
- 发布后自动收藏
- 已发布/已收藏商品自动过滤
- 多账号管理，Cookie 自动验证

## 技术栈

- Python 3.8+
- CustomTkinter（Linear 深色主题）
- 仅依赖 Python 标准库 + CustomTkinter

## 安装

```bash
pip install customtkinter
```

## 运行

```bash
python 闲鱼转卖助手_副本.py
```

或直接双击 `闲鱼转卖助手.exe`。

## 使用步骤

1. **添加账号**：菜单栏 → 账户 → 账号管理，填写闲鱼 Cookie、阿奇索 Cookie、Authorization
2. **搜索商品**：输入关键词 → 搜索
3. **发布**：选中商品 → 🚀 发布到闲鱼

## 打包

```bash
pip install pyinstaller
pyinstaller --noconsole --onefile --name "闲鱼转卖助手" --collect-all customtkinter 闲鱼转卖助手_副本.py
```

## 目录结构

```
├── 闲鱼转卖助手_副本.py    # 主程序
├── .gitignore
├── README.md
└── requirements.txt
```
