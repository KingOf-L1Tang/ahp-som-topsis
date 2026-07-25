"""
AHP-SOM-TOPSIS 综合评价系统 - Flask 后端
"""

import os
import json
import datetime
import numpy as np
from flask import Flask, render_template, request, jsonify, session, send_file, redirect, url_for

from algorithms.ahp import run_ahp, combine_expert_matrices, calculate_weights, calculate_consistency, RI_TABLE
from algorithms.topsis import run_topsis
from algorithms.som import run_som
import data_store

app = Flask(__name__)
app.secret_key = 'ahp_som_topsis_secret_key_2024'

# 路径配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
OUTPUT_DIR = os.path.join(BASE_DIR, 'outputs')

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ============ 辅助函数 ============

def parse_fraction(val):
    """解析分数字符串，如 '1/7' -> 1/7"""
    val = str(val).strip()
    if '/' in val:
        parts = val.split('/')
        return float(parts[0]) / float(parts[1])
    return float(val)


def matrix_to_list(matrix):
    """numpy 矩阵转列表"""
    if isinstance(matrix, np.ndarray):
        return matrix.tolist()
    return matrix


def to_native(val):
    """将 numpy 类型转换为 Python 原生类型"""
    if isinstance(val, (np.bool_,)):
        return bool(val)
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        return float(val)
    if isinstance(val, np.ndarray):
        return val.tolist()
    return val


def serialize_ahp_result(result):
    """序列化 AHP 结果为 JSON 可格式"""
    return {
        'indicator_names': result['indicator_names'],
        'n': int(result['n']),
        'm': int(result['m']),
        'combined_matrix': matrix_to_list(result['combined_matrix']),
        'weights': matrix_to_list(result['weights']),
        'row_products': matrix_to_list(result['row_products']),
        'nth_roots': matrix_to_list(result['nth_roots']),
        'aw_vector': matrix_to_list(result['aw_vector']),
        'lambda_max': float(result['lambda_max']),
        'ci': float(result['ci']),
        'ri': float(result['ri']),
        'cr': float(result['cr']),
        'passed': bool(result['passed']),
        'expert_results': [{
            'expert_id': int(e['expert_id']),
            'weights': matrix_to_list(e['weights']),
            'lambda_max': float(e['lambda_max']),
            'ci': float(e['ci']),
            'ri': float(e['ri']),
            'cr': float(e['cr']),
            'passed': bool(e['passed'])
        } for e in result['expert_results']]
    }


def serialize_topsis_result(result):
    """序列化 TOPSIS 结果为 JSON 可格式"""
    return {
        'sample_names': result['sample_names'],
        'indicator_names': result['indicator_names'],
        'm': int(result['m']),
        'n': int(result['n']),
        'data_matrix': matrix_to_list(result['data_matrix']),
        'weights': matrix_to_list(result['weights']),
        'indicator_types': result['indicator_types'],
        'moderate_values': [float(v) if v is not None else None for v in result['moderate_values']],
        'std_details': [{
            'type': d['type'],
            'type_en': d['type_en'],
            'd_best': float(d['d_best']) if d['d_best'] is not None else None
        } for d in result['std_details']],
        'standardized': matrix_to_list(result['standardized']),
        'weighted': matrix_to_list(result['weighted']),
        'z_plus': matrix_to_list(result['z_plus']),
        'z_minus': matrix_to_list(result['z_minus']),
        'd_plus': matrix_to_list(result['d_plus']),
        'd_minus': matrix_to_list(result['d_minus']),
        'closeness': matrix_to_list(result['closeness']),
        'ranking': [int(r) for r in result['ranking']]
    }


# ============ 页面路由 ============

@app.route('/')
def index():
    """首页"""
    return render_template('index.html')


@app.route('/config')
def config():
    """配置页面"""
    return render_template('config.html')


@app.route('/ahp')
def ahp():
    """AHP 页面"""
    return render_template('ahp.html')


@app.route('/topsis')
def topsis():
    """TOPSIS 页面"""
    return render_template('topsis.html')


@app.route('/som')
def som():
    """SOM 页面"""
    return render_template('som.html')


# ============ API: 配置 ============

@app.route('/api/config/save', methods=['POST'])
def save_config():
    """保存配置（指标数量、问卷份数、指标名称）"""
    data = request.json
    n = int(data.get('n', 6))
    m = int(data.get('m', 3))
    indicator_names = data.get('indicator_names', [f'指标{i+1}' for i in range(n)])
    target_name = data.get('target_name', '目标层')

    config = {
        'n': n,
        'm': m,
        'indicator_names': indicator_names,
        'target_name': target_name
    }
    data_store.save_config(config)
    return jsonify({'success': True, 'config': config})


@app.route('/api/config/get', methods=['GET'])
def get_config():
    """获取当前配置"""
    config = data_store.load_config()
    return jsonify({'config': config})


# ============ API: AHP ============

@app.route('/api/ahp/calculate', methods=['POST'])
def ahp_calculate():
    """AHP 计算"""
    data = request.json
    matrices_data = data.get('matrices', [])
    indicator_names = data.get('indicator_names', [])
    target_name = data.get('target_name', '目标层')

    if not matrices_data:
        return jsonify({'success': False, 'error': '请提供至少一份问卷数据'}), 400

    # 解析判断矩阵
    matrices = []
    for mat_data in matrices_data:
        n = len(mat_data)
        mat = np.ones((n, n))
        for i in range(n):
            for j in range(n):
                mat[i][j] = parse_fraction(mat_data[i][j])
        matrices.append(mat)

    if not indicator_names:
        indicator_names = [f'指标{i+1}' for i in range(matrices[0].shape[0])]

    # 运行 AHP
    result = run_ahp(matrices, indicator_names)

    # 序列化结果
    serialized = serialize_ahp_result(result)

    # 保存到服务端文件存储
    data_store.save_ahp_result(serialized, matrices_data, indicator_names, target_name)

    return jsonify({'success': True, 'result': serialized})


@app.route('/api/ahp/result', methods=['GET'])
def ahp_result():
    """获取 AHP 计算结果"""
    result = data_store.load_ahp_result()
    return jsonify({'result': result})


@app.route('/api/questionnaire/save', methods=['POST'])
def save_questionnaire():
    """保存问卷数据为 JSON 文件"""
    data = request.json
    matrices = data.get('matrices', [])
    indicator_names = data.get('indicator_names', [])
    target_name = data.get('target_name', '目标层')
    m = len(matrices)

    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'questionnaire_{timestamp}.json'
    filepath = os.path.join(UPLOAD_DIR, filename)

    save_data = {
        'save_time': timestamp,
        'target_name': target_name,
        'indicator_names': indicator_names,
        'n': len(indicator_names),
        'm': m,
        'questionnaires': matrices
    }

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(save_data, f, ensure_ascii=False, indent=2)

    return jsonify({
        'success': True,
        'filename': filename,
        'message': f'问卷已保存为 {filename}'
    })


@app.route('/api/questionnaire/list', methods=['GET'])
def list_questionnaires():
    """列出已保存的问卷"""
    files = []
    if os.path.exists(UPLOAD_DIR):
        for f in os.listdir(UPLOAD_DIR):
            if f.endswith('.json'):
                filepath = os.path.join(UPLOAD_DIR, f)
                stat = os.stat(filepath)
                files.append({
                    'filename': f,
                    'size': stat.st_size,
                    'modify_time': datetime.datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                })
    files.sort(key=lambda x: x['modify_time'], reverse=True)
    return jsonify({'files': files})


@app.route('/api/questionnaire/load/<filename>', methods=['GET'])
def load_questionnaire(filename):
    """加载已保存的问卷"""
    filepath = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(filepath):
        return jsonify({'success': False, 'error': '文件不存在'}), 404

    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return jsonify({'success': True, 'data': data})


@app.route('/api/questionnaire/download/<filename>', methods=['GET'])
def download_questionnaire(filename):
    """下载问卷文件"""
    filepath = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(filepath):
        return jsonify({'success': False, 'error': '文件不存在'}), 404
    return send_file(filepath, as_attachment=True, download_name=filename)


# ============ API: TOPSIS ============

@app.route('/api/topsis/calculate', methods=['POST'])
def topsis_calculate():
    """TOPSIS 计算"""
    data = request.json
    data_matrix_raw = data.get('data_matrix', [])
    sample_names = data.get('sample_names', [])
    indicator_names = data.get('indicator_names', [])
    indicator_types = data.get('indicator_types', [])
    moderate_values = data.get('moderate_values', [])
    weights = data.get('weights', None)

    if not data_matrix_raw:
        return jsonify({'success': False, 'error': '请提供评价数据矩阵'}), 400

    # 解析数据矩阵
    m = len(data_matrix_raw)
    n = len(data_matrix_raw[0])
    data_matrix = np.zeros((m, n))
    for i in range(m):
        for j in range(n):
            data_matrix[i][j] = float(data_matrix_raw[i][j])

    # 获取权重
    if weights is None:
        ahp_result = data_store.load_ahp_result()
        if ahp_result and 'weights' in ahp_result:
            weights = ahp_result['weights']
        else:
            weights = [1.0 / n] * n

    weights = np.array(weights, dtype=float)

    # 处理指标类型
    if not indicator_types:
        indicator_types = ['positive'] * n

    # 处理适度值
    mod_vals = []
    for j in range(n):
        if indicator_types[j] == 'moderate':
            val = moderate_values[j] if j < len(moderate_values) and moderate_values[j] is not None else 0.0
            mod_vals.append(float(val))
        else:
            mod_vals.append(None)

    if not sample_names:
        sample_names = [f'样本{i+1}' for i in range(m)]
    if not indicator_names:
        indicator_names = [f'指标{j+1}' for j in range(n)]

    # 运行 TOPSIS
    result = run_topsis(data_matrix, weights, indicator_types, mod_vals,
                        sample_names=sample_names, indicator_names=indicator_names)

    serialized = serialize_topsis_result(result)
    data_store.save_topsis_result(serialized, data_matrix_raw)

    return jsonify({'success': True, 'result': serialized})


@app.route('/api/topsis/result', methods=['GET'])
def topsis_result():
    """获取 TOPSIS 计算结果"""
    result = data_store.load_topsis_result()
    return jsonify({'result': result})


@app.route('/api/topsis/load_data', methods=['GET'])
def topsis_load_data():
    """从 TOPSIS 数据加载到 SOM"""
    data_matrix = data_store.load_topsis_data()
    topsis_result = data_store.load_topsis_result()
    sample_names = topsis_result.get('sample_names', None) if topsis_result else None
    indicator_names = topsis_result.get('indicator_names', None) if topsis_result else None
    return jsonify({
        'data_matrix': data_matrix,
        'sample_names': sample_names,
        'indicator_names': indicator_names
    })


# ============ API: SOM ============

@app.route('/api/som/calculate', methods=['POST'])
def som_calculate():
    """SOM 计算并生成 PDF"""
    data = request.json
    data_matrix_raw = data.get('data_matrix', [])
    sample_names = data.get('sample_names', [])
    indicator_names = data.get('indicator_names', [])
    grid_rows = int(data.get('grid_rows', 4))
    grid_cols = int(data.get('grid_cols', 4))
    iterations = int(data.get('iterations', 1000))

    if not data_matrix_raw:
        return jsonify({'success': False, 'error': '请提供数据矩阵'}), 400

    # 解析数据矩阵
    m = len(data_matrix_raw)
    n = len(data_matrix_raw[0])
    data_matrix = np.zeros((m, n))
    for i in range(m):
        for j in range(n):
            data_matrix[i][j] = float(data_matrix_raw[i][j])

    if not sample_names:
        sample_names = [f'样本{i+1}' for i in range(m)]
    if not indicator_names:
        indicator_names = [f'指标{j+1}' for j in range(n)]

    # 生成 PDF 路径
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    pdf_filename = f'som_result_{timestamp}.pdf'
    pdf_path = os.path.join(OUTPUT_DIR, pdf_filename)

    # 运行 SOM
    result = run_som(data_matrix, grid_size=(grid_rows, grid_cols),
                     iterations=iterations,
                     sample_names=sample_names,
                     indicator_names=indicator_names,
                     output_pdf_path=pdf_path)

    # 序列化结果
    serialized = {
        'm': int(result['m']),
        'n': int(result['n']),
        'grid_size': [int(result['grid_size'][0]), int(result['grid_size'][1])],
        'best_k': int(result['best_k']),
        'sample_clusters': [int(c) for c in result['sample_clusters']],
        'bmu_coords': [[int(coord[0]), int(coord[1])] for coord in result['bmu_coords']],
        'sample_names': result['sample_names'],
        'indicator_names': result['indicator_names'],
        'cluster_stats': {
            str(cid): {
                'count': int(result['cluster_stats'][cid]['count']),
                'means': matrix_to_list(result['cluster_stats'][cid]['means'])
            }
            for cid in range(result['best_k'])
        },
        'pdf_filename': pdf_filename
    }

    data_store.save_json(os.path.join(data_store.DATA_DIR, 'som_result.json'), serialized)
    return jsonify({'success': True, 'result': serialized})


@app.route('/api/som/result', methods=['GET'])
def som_result():
    """获取 SOM 计算结果"""
    result = data_store.load_json(os.path.join(data_store.DATA_DIR, 'som_result.json'))
    return jsonify({'result': result})


@app.route('/api/som/download/<filename>', methods=['GET'])
def som_download(filename):
    """下载 SOM PDF 文件"""
    filepath = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        return jsonify({'success': False, 'error': '文件不存在'}), 404
    return send_file(filepath, as_attachment=True, download_name=filename)


# ============ API: 数据导入导出 ============

@app.route('/api/data/import', methods=['POST'])
def import_data():
    """导入 CSV/JSON 数据"""
    # 简化实现：接收 JSON 格式数据
    data = request.json
    return jsonify({'success': True, 'data': data})


@app.route('/api/ri_table', methods=['GET'])
def get_ri_table():
    """获取 RI 表"""
    return jsonify({'ri_table': {str(k): v for k, v in RI_TABLE.items()}})


# ============ 启动 ============

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(host=host, port=port, debug=debug)
