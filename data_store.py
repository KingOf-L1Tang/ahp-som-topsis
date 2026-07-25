"""
服务端数据存储模块
解决 Flask session（Cookie）4KB 大小限制问题
将数据保存到服务端文件，而非 Cookie
"""

import os
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data_cache')

os.makedirs(DATA_DIR, exist_ok=True)

# 数据文件路径
CONFIG_FILE = os.path.join(DATA_DIR, 'config.json')
AHP_FILE = os.path.join(DATA_DIR, 'ahp_result.json')
AHP_MATRICES_FILE = os.path.join(DATA_DIR, 'ahp_matrices.json')
TOPSIS_FILE = os.path.join(DATA_DIR, 'topsis_result.json')
TOPSIS_DATA_FILE = os.path.join(DATA_DIR, 'topsis_data.json')


def save_json(filepath, data):
    """保存数据到 JSON 文件"""
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[data_store] 保存失败 {filepath}: {e}")
        return False


def load_json(filepath):
    """从 JSON 文件读取数据"""
    try:
        if not os.path.exists(filepath):
            return None
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"[data_store] 读取失败 {filepath}: {e}")
        return None


# ===== 配置 =====
def save_config(config):
    return save_json(CONFIG_FILE, config)

def load_config():
    return load_json(CONFIG_FILE)


# ===== AHP =====
def save_ahp_result(result, matrices, indicator_names, target_name):
    """保存 AHP 结果及相关数据"""
    save_json(AHP_FILE, result)
    save_json(AHP_MATRICES_FILE, {
        'matrices': matrices,
        'indicator_names': indicator_names,
        'target_name': target_name
    })

def load_ahp_result():
    return load_json(AHP_FILE)

def load_ahp_matrices():
    return load_json(AHP_MATRICES_FILE)


# ===== TOPSIS =====
def save_topsis_result(result, data_matrix):
    """保存 TOPSIS 结果及原始数据矩阵"""
    save_json(TOPSIS_FILE, result)
    save_json(TOPSIS_DATA_FILE, data_matrix)

def load_topsis_result():
    return load_json(TOPSIS_FILE)

def load_topsis_data():
    return load_json(TOPSIS_DATA_FILE)
