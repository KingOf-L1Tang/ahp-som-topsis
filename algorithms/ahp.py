"""
层次分析法 (AHP) 算法模块
参考文档中的公式实现：
- 公式2: 几何平均法合并专家矩阵
- 公式3: 几何平均法（方根法）计算权重
- 公式4: 一致性指标 CI
- 公式5: 一致性比率 CR
- 公式6: 最大特征值 λmax
"""

import numpy as np

# 平均随机一致性指标 RI 表（矩阵阶数 1~15）
RI_TABLE = {
    1: 0.00, 2: 0.00, 3: 0.52, 4: 0.89, 5: 1.12,
    6: 1.26, 7: 1.36, 8: 1.41, 9: 1.46, 10: 1.49,
    11: 1.52, 12: 1.54, 13: 1.56, 14: 1.58, 15: 1.59
}


def combine_expert_matrices(matrices):
    """
    公式2: 使用几何平均法合并多位专家的判断矩阵
    Ā = (∏_{k=1}^{m} a_{ij}^k) ^ (1/m)

    参数:
        matrices: list of np.ndarray, 每位专家的判断矩阵
    返回:
        combined: np.ndarray, 合并后的判断矩阵
    """
    m = len(matrices)
    n = matrices[0].shape[0]
    combined = np.ones((n, n))
    for mat in matrices:
        combined = combined * mat
    combined = combined ** (1.0 / m)
    return combined


def calculate_weights(matrix):
    """
    公式3: 使用几何平均法（方根法）计算权重向量
    W_i = (∏_{j=1}^{n} a_{ij}) ^ (1/n) / Σ_{i=1}^{n} (∏_{j=1}^{n} a_{ij}) ^ (1/n)

    步骤:
        1. 将矩阵元素按行相乘得到新向量 B
        2. 对新向量的每个分量开 n 次方，得到特征向量 M
        3. 对向量 M 归一化，得到权重向量 W

    参数:
        matrix: np.ndarray, 判断矩阵
    返回:
        weights: np.ndarray, 权重向量
        row_products: np.ndarray, 行乘积向量 B
        nth_roots: np.ndarray, 开 n 次方后的向量 M
    """
    n = matrix.shape[0]
    # 步骤1: 按行相乘
    row_products = np.prod(matrix, axis=1)
    # 步骤2: 开 n 次方
    nth_roots = row_products ** (1.0 / n)
    # 步骤3: 归一化
    weights = nth_roots / np.sum(nth_roots)
    return weights, row_products, nth_roots


def calculate_lambda_max(matrix, weights):
    """
    公式6: 计算判断矩阵的最大特征值
    λmax = (1/n) * Σ_{i=1}^{n} [ĀW]_i / W_i

    参数:
        matrix: np.ndarray, 判断矩阵
        weights: np.ndarray, 权重向量
    返回:
        lambda_max: float, 最大特征值
        aw_vector: np.ndarray, ĀW 向量
    """
    n = matrix.shape[0]
    aw_vector = matrix @ weights
    lambda_max = np.sum(aw_vector / weights) / n
    return lambda_max, aw_vector


def calculate_consistency(matrix, weights=None):
    """
    公式4、5: 一致性检验
    CI = (λmax - n) / (n - 1)
    CR = CI / RI

    参数:
        matrix: np.ndarray, 判断矩阵
        weights: np.ndarray (可选), 权重向量。如未提供则自动计算
    返回:
        dict: 包含 lambda_max, CI, RI, CR, passed 等信息
    """
    n = matrix.shape[0]

    if weights is None:
        weights, _, _ = calculate_weights(matrix)

    lambda_max, aw_vector = calculate_lambda_max(matrix, weights)

    # 公式4: CI
    if n > 1:
        ci = (lambda_max - n) / (n - 1)
    else:
        ci = 0.0

    # RI 查表
    ri = RI_TABLE.get(n, RI_TABLE[15])

    # 公式5: CR
    if ri > 0:
        cr = ci / ri
    else:
        cr = 0.0

    return {
        'lambda_max': float(lambda_max),
        'ci': float(ci),
        'ri': float(ri),
        'cr': float(cr),
        'passed': cr < 0.1,
        'aw_vector': aw_vector,
        'n': n
    }


def run_ahp(matrices, indicator_names=None):
    """
    AHP 完整计算流程

    参数:
        matrices: list of np.ndarray, 多位专家的判断矩阵
        indicator_names: list of str, 指标名称列表
    返回:
        dict: 包含所有计算结果的字典
    """
    n = matrices[0].shape[0]
    if indicator_names is None:
        indicator_names = [f'指标{i+1}' for i in range(n)]

    # 1. 合并专家矩阵（公式2）
    combined_matrix = combine_expert_matrices(matrices)

    # 2. 计算权重（公式3）
    weights, row_products, nth_roots = calculate_weights(combined_matrix)

    # 3. 一致性检验（公式4、5、6）
    consistency = calculate_consistency(combined_matrix, weights)

    # 4. 每位专家矩阵的一致性检验
    expert_consistency = []
    for i, mat in enumerate(matrices):
        exp_weights, _, _ = calculate_weights(mat)
        exp_cons = calculate_consistency(mat, exp_weights)
        expert_consistency.append({
            'expert_id': i + 1,
            'weights': exp_weights,
            **{k: v for k, v in exp_cons.items() if k != 'aw_vector'}
        })

    return {
        'indicator_names': indicator_names,
        'n': n,
        'm': len(matrices),
        'combined_matrix': combined_matrix,
        'weights': weights,
        'row_products': row_products,
        'nth_roots': nth_roots,
        'aw_vector': consistency['aw_vector'],
        'lambda_max': consistency['lambda_max'],
        'ci': consistency['ci'],
        'ri': consistency['ri'],
        'cr': consistency['cr'],
        'passed': consistency['passed'],
        'expert_results': expert_consistency
    }


def format_matrix_for_display(matrix, row_labels=None, col_labels=None, precision=4):
    """
    格式化矩阵为可显示的列表
    """
    rows, cols = matrix.shape
    result = []
    for i in range(rows):
        row = []
        for j in range(cols):
            val = matrix[i][j]
            if abs(val - round(val)) < 1e-10:
                row.append(str(int(round(val))))
            else:
                row.append(f'{val:.{precision}f}')
        result.append(row)

    return {
        'data': result,
        'row_labels': row_labels or [f'指标{i+1}' for i in range(rows)],
        'col_labels': col_labels or [f'指标{i+1}' for i in range(cols)]
    }
