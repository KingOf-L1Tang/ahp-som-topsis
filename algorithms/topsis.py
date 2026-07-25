"""
TOPSIS 法算法模块
参考文档中的公式实现：
- 公式2: 正向性指标标准化
- 公式3: 负向性指标标准化
- 公式4: 适度性指标标准化
- 公式5: 加权标准化矩阵
- 公式6、7: 正理想解和负理想解
- 公式8、9: 欧氏距离
- 公式10: 相对贴近度 Ci
"""

import numpy as np


def standardize_positive(x_j):
    """
    公式2: 正向性指标标准化（数值越大越好）
    y_ij = (x_ij - min(x_j)) / (max(x_j) - min(x_j))
    """
    min_val = np.min(x_j)
    max_val = np.max(x_j)
    if max_val - min_val < 1e-15:
        return np.ones_like(x_j) * 0.5
    return (x_j - min_val) / (max_val - min_val)


def standardize_negative(x_j):
    """
    公式3: 负向性指标标准化（数值越小越好）
    y_ij = (max(x_j) - x_ij) / (max(x_j) - min(x_j))
    """
    min_val = np.min(x_j)
    max_val = np.max(x_j)
    if max_val - min_val < 1e-15:
        return np.ones_like(x_j) * 0.5
    return (max_val - x_j) / (max_val - min_val)


def standardize_moderate(x_j, d_best):
    """
    公式4: 适度性指标标准化（存在最优取值，偏离则评价效果下降）
    y_ij = 1 - |x_ij - d_best| / max|x_ij - d_best|
    """
    deviations = np.abs(x_j - d_best)
    max_dev = np.max(deviations)
    if max_dev < 1e-15:
        return np.ones_like(x_j)
    return 1.0 - deviations / max_dev


def standardize_matrix(data_matrix, indicator_types, moderate_values):
    """
    对原始数据矩阵进行标准化处理

    参数:
        data_matrix: np.ndarray, 原始数据矩阵 (m个样本 × n个指标)
        indicator_types: list of str, 每个指标的类型 ('positive', 'negative', 'moderate')
        moderate_values: list of float, 适度指标的最优值（非适度指标可为 None）
    返回:
        standardized: np.ndarray, 标准化后的矩阵
        details: list of dict, 每个指标的标准化详情
    """
    m, n = data_matrix.shape
    standardized = np.zeros((m, n))
    details = []

    for j in range(n):
        x_j = data_matrix[:, j]
        itype = indicator_types[j]

        if itype == 'positive':
            y_j = standardize_positive(x_j)
            detail = {'type': '正向', 'type_en': 'positive', 'd_best': None}
        elif itype == 'negative':
            y_j = standardize_negative(x_j)
            detail = {'type': '负向', 'type_en': 'negative', 'd_best': None}
        elif itype == 'moderate':
            d_best = moderate_values[j]
            y_j = standardize_moderate(x_j, d_best)
            detail = {'type': '适度', 'type_en': 'moderate', 'd_best': float(d_best)}
        else:
            raise ValueError(f'未知的指标类型: {itype}')

        # 为保证标准化处理后指标的有效性，在结果后增加 0.0001
        y_j = y_j + 0.0001

        standardized[:, j] = y_j
        details.append(detail)

    return standardized, details


def calculate_weighted_matrix(standardized, weights):
    """
    公式5: 计算加权标准化矩阵
    z_ij = w_x * y_ij
    """
    return standardized * weights[np.newaxis, :]


def find_ideal_solutions(weighted_matrix):
    """
    公式6、7: 确定正理想解和负理想解
    Z+_j = max(z_1j, z_2j, ..., z_mj)
    Z-_j = min(z_1j, z_2j, ..., z_mj)
    """
    z_plus = np.max(weighted_matrix, axis=0)
    z_minus = np.min(weighted_matrix, axis=0)
    return z_plus, z_minus


def calculate_distances(weighted_matrix, z_plus, z_minus):
    """
    公式8、9: 计算每个方案到正理想解和负理想解的欧氏距离
    D_i+ = sqrt(Σ (z_ij - Z_j+)^2)
    D_i- = sqrt(Σ (z_ij - Z_j-)^2)
    """
    m = weighted_matrix.shape[0]
    d_plus = np.zeros(m)
    d_minus = np.zeros(m)

    for i in range(m):
        d_plus[i] = np.sqrt(np.sum((weighted_matrix[i, :] - z_plus) ** 2))
        d_minus[i] = np.sqrt(np.sum((weighted_matrix[i, :] - z_minus) ** 2))

    return d_plus, d_minus


def calculate_closeness(d_plus, d_minus):
    """
    公式10: 计算相对贴近度
    C_i = D_i- / (D_i- + D_i+)
    """
    closeness = np.zeros(len(d_plus))
    for i in range(len(d_plus)):
        denom = d_minus[i] + d_plus[i]
        if denom < 1e-15:
            closeness[i] = 0.0
        else:
            closeness[i] = d_minus[i] / denom
    return closeness


def run_topsis(data_matrix, weights, indicator_types, moderate_values,
               sample_names=None, indicator_names=None):
    """
    TOPSIS 完整计算流程

    参数:
        data_matrix: np.ndarray, 原始数据矩阵 (m×n)
        weights: np.ndarray, AHP 计算的权重向量
        indicator_types: list of str, 指标类型
        moderate_values: list, 适度指标的最优值
        sample_names: list of str, 样本名称
        indicator_names: list of str, 指标名称
    返回:
        dict: 包含所有计算结果的字典
    """
    m, n = data_matrix.shape

    if sample_names is None:
        sample_names = [f'样本{i+1}' for i in range(m)]
    if indicator_names is None:
        indicator_names = [f'指标{j+1}' for j in range(n)]

    # 1. 标准化处理（公式2、3、4）
    standardized, std_details = standardize_matrix(data_matrix, indicator_types, moderate_values)

    # 2. 加权标准化矩阵（公式5）
    weighted = calculate_weighted_matrix(standardized, weights)

    # 3. 正负理想解（公式6、7）
    z_plus, z_minus = find_ideal_solutions(weighted)

    # 4. 欧氏距离（公式8、9）
    d_plus, d_minus = calculate_distances(weighted, z_plus, z_minus)

    # 5. 相对贴近度（公式10）
    closeness = calculate_closeness(d_plus, d_minus)

    # 6. 排序
    ranking = np.argsort(-closeness) + 1  # 降序排列，排名从1开始
    # 创建排名数组（每个样本的排名）
    rank_array = np.zeros(m, dtype=int)
    sorted_indices = np.argsort(-closeness)
    for rank, idx in enumerate(sorted_indices):
        rank_array[idx] = rank + 1

    return {
        'sample_names': sample_names,
        'indicator_names': indicator_names,
        'm': m,
        'n': n,
        'data_matrix': data_matrix,
        'weights': weights,
        'indicator_types': indicator_types,
        'moderate_values': moderate_values,
        'std_details': std_details,
        'standardized': standardized,
        'weighted': weighted,
        'z_plus': z_plus,
        'z_minus': z_minus,
        'd_plus': d_plus,
        'd_minus': d_minus,
        'closeness': closeness,
        'ranking': rank_array
    }
