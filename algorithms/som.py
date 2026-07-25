"""
自组织映射 (SOM) 算法模块
使用 MiniSom 进行训练，KMeans 进行节点聚类
可视化包括: U-矩阵、命中图、节点聚类图
支持导出为 PDF 格式
"""

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from minisom import MiniSom
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import io
import os

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


def train_som(data_matrix, grid_size=(4, 4), sigma=1.0, learning_rate=0.5,
              iterations=1000, random_seed=42):
    """
    训练 SOM 模型

    参数:
        data_matrix: np.ndarray, 原始数据矩阵 (m×n)
        grid_size: tuple, SOM 网格大小 (rows, cols)
        sigma: float, 邻域半径
        learning_rate: float, 学习率
        iterations: int, 训练迭代次数
        random_seed: int, 随机种子
    返回:
        dict: 包含 SOM 模型和训练结果
    """
    m, n = data_matrix.shape

    # 数据标准化
    scaler = StandardScaler()
    data_scaled = scaler.fit_transform(data_matrix)

    # 创建并训练 SOM
    som = MiniSom(grid_size[0], grid_size[1], n,
                  sigma=sigma, learning_rate=learning_rate,
                  random_seed=random_seed)
    som.pca_weights_init(data_scaled)
    som.train_random(data_scaled, iterations)

    # 获取每个样本的 BMU (Best Matching Unit) 坐标
    bmu_coords = []
    for i in range(m):
        bmu = som.winner(data_scaled[i])
        bmu_coords.append(bmu)
    bmu_coords = np.array(bmu_coords)

    # 获取 SOM 权重矩阵
    weights = som.get_weights()

    # 对 SOM 节点权重进行 KMeans 聚类
    n_nodes = grid_size[0] * grid_size[1]
    node_weights = weights.reshape(n_nodes, n)

    # 自动选择 k 值（使用轮廓系数）
    best_k = 3
    best_score = -1
    max_k = min(n_nodes - 1, 8)
    min_k = min(2, max_k)

    from sklearn.metrics import silhouette_score
    for k in range(min_k, max_k + 1):
        try:
            km = KMeans(n_clusters=k, random_state=random_seed, n_init=10)
            labels = km.fit_predict(node_weights)
            if len(set(labels)) > 1:
                score = silhouette_score(node_weights, labels)
                if score > best_score:
                    best_score = score
                    best_k = k
        except Exception:
            continue

    km = KMeans(n_clusters=best_k, random_state=random_seed, n_init=10)
    node_labels = km.fit_predict(node_weights)
    node_labels_2d = node_labels.reshape(grid_size[0], grid_size[1])

    # 为每个样本分配聚类标签
    sample_clusters = []
    for i in range(m):
        r, c = bmu_coords[i]
        sample_clusters.append(int(node_labels_2d[r, c]))

    # 计算每个聚类的样本数量和指标均值
    cluster_stats = {}
    for cluster_id in range(best_k):
        mask = np.array(sample_clusters) == cluster_id
        count = int(np.sum(mask))
        if count > 0:
            means = np.mean(data_matrix[mask], axis=0)
        else:
            means = np.zeros(n)
        cluster_stats[cluster_id] = {
            'count': count,
            'means': means
        }

    return {
        'som': som,
        'scaler': scaler,
        'data_scaled': data_scaled,
        'bmu_coords': bmu_coords,
        'weights': weights,
        'grid_size': grid_size,
        'node_labels': node_labels,
        'node_labels_2d': node_labels_2d,
        'sample_clusters': sample_clusters,
        'best_k': best_k,
        'cluster_stats': cluster_stats,
        'n': n,
        'm': m
    }


def plot_u_matrix(som_result, ax=None):
    """
    绘制 U-矩阵（Unified Distance Matrix）
    反映节点间的平均距离，颜色较亮区域代表类间边界更明显
    """
    som = som_result['som']
    grid_size = som_result['grid_size']

    if ax is None:
        fig, ax = plt.subplots(figsize=(6, 5))

    # 计算 U-矩阵
    u_matrix = np.zeros((grid_size[0] * 2 - 1, grid_size[1] * 2 - 1))
    weights = som.get_weights()

    for i in range(grid_size[0]):
        for j in range(grid_size[1]):
            # 计算与邻居的平均距离
            distances = []
            for di, dj in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                ni, nj = i + di, j + dj
                if 0 <= ni < grid_size[0] and 0 <= nj < grid_size[1]:
                    dist = np.linalg.norm(weights[i, j] - weights[ni, nj])
                    distances.append(dist)
            u_matrix[i * 2, j * 2] = np.mean(distances) if distances else 0
            # 填充中间格子
            for di, dj in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                ni, nj = i + di, j + dj
                if 0 <= ni < grid_size[0] and 0 <= nj < grid_size[1]:
                    dist = np.linalg.norm(weights[i, j] - weights[ni, nj])
                    u_matrix[i * 2 + di, j * 2 + dj] = dist

    im = ax.imshow(u_matrix, cmap='bone_r', interpolation='nearest')
    ax.set_title('U-矩阵 (Unified Distance Matrix)', fontsize=13, fontweight='bold')
    ax.set_xlabel('网格列')
    ax.set_ylabel('网格行')
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label='节点间距离')

    return ax


def plot_hit_map(som_result, sample_names=None, ax=None):
    """
    绘制命中图
    展示各节点样本命中数量及密度分布
    """
    som = som_result['som']
    grid_size = som_result['grid_size']
    bmu_coords = som_result['bmu_coords']

    if ax is None:
        fig, ax = plt.subplots(figsize=(6, 5))

    # 统计每个节点的命中次数
    hits = np.zeros(grid_size)
    for coord in bmu_coords:
        hits[coord[0], coord[1]] += 1

    # 绘制热力图
    im = ax.imshow(hits, cmap='YlOrRd', interpolation='nearest')
    ax.set_title('命中图 (Hit Map)', fontsize=13, fontweight='bold')
    ax.set_xlabel('网格列')
    ax.set_ylabel('网格行')

    # 在每个格子中标注命中数量
    for i in range(grid_size[0]):
        for j in range(grid_size[1]):
            if hits[i, j] > 0:
                ax.text(j, i, int(hits[i, j]), ha='center', va='center',
                        fontsize=12, fontweight='bold', color='black')

    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label='样本命中数')

    return ax


def plot_cluster_map(som_result, ax=None):
    """
    绘制节点聚类图
    展示 SOM 网格上不同类别的空间分布情况
    """
    grid_size = som_result['grid_size']
    node_labels_2d = som_result['node_labels_2d']
    best_k = som_result['best_k']

    if ax is None:
        fig, ax = plt.subplots(figsize=(6, 5))

    # 使用离散颜色映射
    cmap = plt.cm.get_cmap('Set1', best_k)
    im = ax.imshow(node_labels_2d, cmap=cmap, interpolation='nearest',
                   vmin=-0.5, vmax=best_k - 0.5)
    ax.set_title(f'节点聚类图 (K={best_k})', fontsize=13, fontweight='bold')
    ax.set_xlabel('网格列')
    ax.set_ylabel('网格行')

    # 在每个格子中标注聚类编号
    for i in range(grid_size[0]):
        for j in range(grid_size[1]):
            ax.text(j, i, f'C{int(node_labels_2d[i, j])}', ha='center', va='center',
                    fontsize=11, fontweight='bold', color='white')

    # 颜色条
    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04, ticks=range(best_k))
    cbar.set_label('聚类编号')

    return ax


def plot_component_planes(som_result, indicator_names=None, axes=None):
    """
    绘制组件平面图（每个指标的权重分布）
    """
    som = som_result['som']
    grid_size = som_result['grid_size']
    n = som_result['n']

    if indicator_names is None:
        indicator_names = [f'指标{i+1}' for i in range(n)]

    if axes is None:
        n_cols = min(3, n)
        n_rows = (n + n_cols - 1) // n_cols
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(4 * n_cols, 4 * n_rows))
        if n == 1:
            axes = np.array([axes])
        axes = axes.flatten()

    weights = som.get_weights()
    for idx in range(n):
        if idx < len(axes):
            im = axes[idx].imshow(weights[:, :, idx], cmap='coolwarm', interpolation='nearest')
            axes[idx].set_title(indicator_names[idx], fontsize=11)
            axes[idx].set_xlabel('网格列')
            axes[idx].set_ylabel('网格行')
            plt.colorbar(im, ax=axes[idx], fraction=0.046, pad=0.04)

    # 隐藏多余的子图
    for idx in range(n, len(axes)):
        axes[idx].set_visible(False)

    return axes


def generate_som_pdf(som_result, sample_names=None, indicator_names=None,
                     output_path=None):
    """
    生成 SOM 可视化 PDF 报告

    参数:
        som_result: dict, train_som 返回的结果
        sample_names: list, 样本名称
        indicator_names: list, 指标名称
        output_path: str, PDF 输出路径。如为 None 则返回字节流
    返回:
        str or bytes: PDF 文件路径或字节流
    """
    if output_path:
        pdf = PdfPages(output_path)
    else:
        buffer = io.BytesIO()
        pdf = PdfPages(buffer)

    # 第一页: U-矩阵
    fig1, ax1 = plt.subplots(figsize=(8, 7))
    plot_u_matrix(som_result, ax=ax1)
    fig1.suptitle('SOM 可视化报告 - U-矩阵', fontsize=16, fontweight='bold', y=0.98)
    fig1.tight_layout(rect=[0, 0, 1, 0.96])
    pdf.savefig(fig1, bbox_inches='tight')
    plt.close(fig1)

    # 第二页: 命中图
    fig2, ax2 = plt.subplots(figsize=(8, 7))
    plot_hit_map(som_result, sample_names=sample_names, ax=ax2)
    fig2.suptitle('SOM 可视化报告 - 命中图', fontsize=16, fontweight='bold', y=0.98)
    fig2.tight_layout(rect=[0, 0, 1, 0.96])
    pdf.savefig(fig2, bbox_inches='tight')
    plt.close(fig2)

    # 第三页: 节点聚类图
    fig3, ax3 = plt.subplots(figsize=(8, 7))
    plot_cluster_map(som_result, ax=ax3)
    fig3.suptitle('SOM 可视化报告 - 节点聚类图', fontsize=16, fontweight='bold', y=0.98)
    fig3.tight_layout(rect=[0, 0, 1, 0.96])
    pdf.savefig(fig3, bbox_inches='tight')
    plt.close(fig3)

    # 第四页: 组件平面图
    n = som_result['n']
    n_cols = min(3, n)
    n_rows = (n + n_cols - 1) // n_cols
    fig4, axes4 = plt.subplots(n_rows, n_cols, figsize=(4 * n_cols, 4 * n_rows))
    if n == 1:
        axes4 = np.array([axes4])
    if isinstance(axes4, np.ndarray):
        axes4 = axes4.flatten()
    else:
        axes4 = np.array([axes4])
    plot_component_planes(som_result, indicator_names=indicator_names, axes=axes4)
    fig4.suptitle('SOM 可视化报告 - 组件平面图', fontsize=16, fontweight='bold', y=0.98)
    fig4.tight_layout(rect=[0, 0, 1, 0.96])
    pdf.savefig(fig4, bbox_inches='tight')
    plt.close(fig4)

    # 第五页: 聚类统计信息
    fig5, ax5 = plt.subplots(figsize=(8, 5))
    ax5.axis('off')
    cluster_stats = som_result['cluster_stats']
    best_k = som_result['best_k']
    table_data = []
    for cid in range(best_k):
        stats = cluster_stats[cid]
        row = [f'聚类 {cid}', str(stats['count'])]
        means = stats['means']
        for val in means:
            row.append(f'{val:.2f}')
        table_data.append(row)

    col_labels = ['聚类编号', '样本数']
    if indicator_names:
        col_labels += indicator_names
    else:
        col_labels += [f'指标{i+1}均值' for i in range(som_result['n'])]

    table = ax5.table(cellText=table_data, colLabels=col_labels,
                      loc='center', cellLoc='center')
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1.2, 1.5)
    ax5.set_title('SOM 聚类统计信息', fontsize=14, fontweight='bold', pad=20)
    pdf.savefig(fig5, bbox_inches='tight')
    plt.close(fig5)

    pdf.close()

    if output_path:
        return output_path
    else:
        buffer.seek(0)
        return buffer.getvalue()


def run_som(data_matrix, grid_size=(4, 4), iterations=1000,
            sample_names=None, indicator_names=None, output_pdf_path=None):
    """
    SOM 完整计算流程

    参数:
        data_matrix: np.ndarray, 原始数据矩阵 (m×n)
        grid_size: tuple, SOM 网格大小
        iterations: int, 训练迭代次数
        sample_names: list, 样本名称
        indicator_names: list, 指标名称
        output_pdf_path: str, PDF 输出路径
    返回:
        dict: 包含所有计算结果和 PDF 路径
    """
    # 训练 SOM
    result = train_som(data_matrix, grid_size=grid_size, iterations=iterations)

    # 添加样本和指标名称
    result['sample_names'] = sample_names or [f'样本{i+1}' for i in range(result['m'])]
    result['indicator_names'] = indicator_names or [f'指标{i+1}' for i in range(result['n'])]

    # 生成 PDF
    if output_pdf_path:
        pdf_path = generate_som_pdf(result, sample_names=result['sample_names'],
                                     indicator_names=result['indicator_names'],
                                     output_path=output_pdf_path)
        result['pdf_path'] = pdf_path

    return result
