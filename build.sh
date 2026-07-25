#!/bin/bash
# Render 构建脚本
# 安装中文字体（确保 SOM PDF 报告中文正常显示）
echo "正在安装中文字体..."
apt-get update -qq 2>/dev/null && apt-get install -y -qq fonts-noto-cjk 2>/dev/null || echo "字体安装跳过（无权限或已存在）"

# 刷新字体缓存
fc-cache -f 2>/dev/null || true

# 安装 Python 依赖
echo "正在安装 Python 依赖..."
pip install -r requirements.txt

echo "构建完成！"
