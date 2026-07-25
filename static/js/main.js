/* ===== 全局工具函数 ===== */

// 显示 Toast 消息
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toastId = 'toast-' + Date.now();
    const bgClass = type === 'success' ? 'text-bg-success' :
                    type === 'error' ? 'text-bg-danger' :
                    type === 'warning' ? 'text-bg-warning' : 'text-bg-info';
    const icon = type === 'success' ? 'bi-check-circle' :
                 type === 'error' ? 'bi-x-circle' :
                 type === 'warning' ? 'bi-exclamation-triangle' : 'bi-info-circle';

    const toastHtml = `
        <div id="${toastId}" class="toast ${bgClass}" role="alert">
            <div class="toast-body">
                <i class="bi ${icon}"></i> ${message}
            </div>
        </div>
    `;
    container.insertAdjacentHTML('beforeend', toastHtml);
    const toastEl = document.getElementById(toastId);
    const toast = new bootstrap.Toast(toastEl, { delay: 3000 });
    toast.show();
    toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
}

// 显示/隐藏加载动画
function showLoading(text = '正在计算中...') {
    const overlay = document.createElement('div');
    overlay.className = 'loading-overlay';
    overlay.id = 'loading-overlay';
    overlay.innerHTML = `
        <div class="spinner-box">
            <div class="spinner-border" role="status"></div>
            <p>${text}</p>
        </div>
    `;
    document.body.appendChild(overlay);
}

function hideLoading() {
    const overlay = document.getElementById('loading-overlay');
    if (overlay) overlay.remove();
}

// POST 请求封装
async function postJSON(url, data) {
    const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    return response.json();
}

// GET 请求封装
async function getJSON(url) {
    const response = await fetch(url);
    return response.json();
}

// 格式化数字
function formatNum(val, precision = 4) {
    if (val === null || val === undefined) return '-';
    const num = parseFloat(val);
    if (isNaN(num)) return '-';
    if (Math.abs(num - Math.round(num)) < 1e-10) return String(Math.round(num));
    return num.toFixed(precision);
}

// 更新步骤进度条
function updateStepBar(currentStep) {
    const steps = ['config', 'ahp', 'topsis', 'som'];
    steps.forEach((step, idx) => {
        const el = document.getElementById(`step-${step}`);
        if (!el) return;
        el.classList.remove('active', 'completed');
        if (idx < currentStep - 1) {
            el.classList.add('completed');
        } else if (idx === currentStep - 1) {
            el.classList.add('active');
        }
    });
}

// 解析分数/小数
function parseFraction(val) {
    if (typeof val === 'number') return val;
    val = String(val).trim();
    if (val.includes('/')) {
        const parts = val.split('/');
        return parseFloat(parts[0]) / parseFloat(parts[1]);
    }
    return parseFloat(val);
}

// 生成表格 HTML
function generateTable(headers, rows, className = 'data-table') {
    let html = `<table class="${className}"><thead><tr>`;
    headers.forEach(h => html += `<th>${h}</th>`);
    html += '</tr></thead><tbody>';
    rows.forEach(row => {
        html += '<tr>';
        row.forEach(cell => html += `<td>${cell}</td>`);
        html += '</tr>';
    });
    html += '</tbody></table>';
    return html;
}

// 下载文件
function downloadFile(url) {
    const a = document.createElement('a');
    a.href = url;
    a.download = '';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

/* ===== Excel 导入/导出工具函数 ===== */

/**
 * 从 Excel 文件解析数据
 * @param {File} file - 用户选择的 Excel 文件
 * @param {boolean} hasHeader - 第一行是否为表头（true=有表头, false=无表头, 'auto'=自动检测）
 * @returns {Promise<{headers: string[], rows: Array[]}>} - 表头和数据行
 */
function parseExcelFile(file, hasHeader = 'auto') {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = function (e) {
            try {
                const data = new Uint8Array(e.target.result);
                const workbook = XLSX.read(data, { type: 'array' });
                const firstSheet = workbook.Sheets[workbook.SheetNames[0]];
                const allRows = XLSX.utils.sheet_to_json(firstSheet, { header: 1, defval: '' });

                if (!allRows || allRows.length === 0) {
                    reject(new Error('Excel 文件为空'));
                    return;
                }

                let headers = [];
                let dataRows = [];

                if (hasHeader === 'auto') {
                    // 自动检测：如果第一行包含非数字内容，则视为表头
                    const firstRow = allRows[0];
                    const hasNonNumber = firstRow.some(function (cell) {
                        const s = String(cell).trim();
                        return s !== '' && isNaN(parseFloat(s));
                    });
                    if (hasNonNumber) {
                        headers = firstRow.map(function (c) { return String(c).trim(); });
                        dataRows = allRows.slice(1);
                    } else {
                        dataRows = allRows;
                    }
                } else if (hasHeader === true || hasHeader === true) {
                    headers = allRows[0].map(function (c) { return String(c).trim(); });
                    dataRows = allRows.slice(1);
                } else {
                    dataRows = allRows;
                }

                // 过滤空行
                dataRows = dataRows.filter(function (row) {
                    return row.some(function (cell) { return String(cell).trim() !== ''; });
                });

                resolve({ headers: headers, rows: dataRows });
            } catch (err) {
                reject(new Error('Excel 解析失败：' + err.message));
            }
        };
        reader.onerror = function () { reject(new Error('文件读取失败')); };
        reader.readAsArrayBuffer(file);
    });
}

/**
 * 触发文件选择对话框（Excel）
 * @param {function(File)} callback - 选择文件后的回调
 */
function triggerExcelFileInput(callback) {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.xlsx,.xls,.csv';
    input.style.display = 'none';
    input.onchange = function () {
        if (input.files && input.files[0]) {
            callback(input.files[0]);
        }
        document.body.removeChild(input);
    };
    document.body.appendChild(input);
    input.click();
}

/**
 * 将数据导出为 Excel 文件
 * @param {string[]} headers - 表头数组
 * @param {Array[]} rows - 数据行数组
 * @param {string} filename - 文件名（不含扩展名）
 */
function exportToExcel(headers, rows, filename) {
    const aoa = [headers].concat(rows);
    const ws = XLSX.utils.aoa_to_sheet(aoa);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'Sheet1');
    XLSX.writeFile(wb, filename + '.xlsx');
}

// 页面加载时更新步骤条
document.addEventListener('DOMContentLoaded', function() {
    const path = window.location.pathname;
    if (path.includes('config')) updateStepBar(1);
    else if (path.includes('ahp')) updateStepBar(2);
    else if (path.includes('topsis')) updateStepBar(3);
    else if (path.includes('som')) updateStepBar(4);
    else updateStepBar(0);
});
