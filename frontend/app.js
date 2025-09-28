const codeField = document.querySelector('#code');
const runForm = document.querySelector('#run-form');
const statusEl = document.querySelector('#status');
const summaryEl = document.querySelector('#summary');
const runsEl = document.querySelector('#runs');
const runButton = document.querySelector('#run-button');

const defaultStrategy = `def strategy(prices, context):
    """Example mean-reversion strategy returning daily weights."""
    lookback = 10
    weights = []

    for idx in range(len(prices) - 1):
        if idx < lookback:
            weights.append(0.0)
            continue
        window = prices[idx - lookback: idx]
        avg_price = sum(window) / len(window)
        if prices[idx] < avg_price * 0.995:
            weights.append(0.75)  # go long
        elif prices[idx] > avg_price * 1.005:
            weights.append(-0.75)  # go short
        else:
            weights.append(0.0)

    return weights
`;

if (!codeField.value.trim()) {
    codeField.value = defaultStrategy;
}

const fields = {
    runs: document.querySelector('#runs'),
    pathLength: document.querySelector('#path-length'),
    mu: document.querySelector('#mu'),
    sigma: document.querySelector('#sigma'),
    capital: document.querySelector('#capital'),
    startPrice: document.querySelector('#start-price'),
    transactionCost: document.querySelector('#transaction-cost'),
    seed: document.querySelector('#seed'),
    priceData: document.querySelector('#price-data'),
};

function parsePriceData(raw) {
    if (!raw.trim()) {
        return null;
    }
    const values = raw
        .split(',')
        .map((value) => value.trim())
        .filter(Boolean)
        .map((value) => Number(value));

    if (values.some((value) => Number.isNaN(value))) {
        throw new Error('Price series contains non-numeric values');
    }

    if (values.length < 2) {
        throw new Error('Provide at least two price points when supplying explicit data');
    }

    return values;
}

function setStatus(message, isError = false) {
    statusEl.textContent = message;
    statusEl.classList.toggle('error', isError);
}

function formatCurrency(value) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
        maximumFractionDigits: value >= 1_000_000 ? 0 : 2,
    }).format(value);
}

function formatPercent(value) {
    const percent = value * 100;
    const fractionDigits = Math.abs(percent) < 1 ? 2 : 1;
    return `${percent.toFixed(fractionDigits)}%`;
}

function renderSummary(summary) {
    summaryEl.innerHTML = '';

    const entries = [
        { label: 'Average Final Capital', value: formatCurrency(summary.average_final_capital) },
        { label: 'Final Capital Std', value: formatCurrency(summary.std_final_capital) },
        { label: 'Best Final Capital', value: formatCurrency(summary.best_final_capital) },
        { label: 'Worst Final Capital', value: formatCurrency(summary.worst_final_capital) },
        { label: 'Average Total Return', value: formatPercent(summary.average_total_return) },
        { label: 'Average Sharpe', value: summary.average_sharpe.toFixed(2) },
    ];

    for (const entry of entries) {
        const card = document.createElement('div');
        card.className = 'summary-card';
        card.innerHTML = `<span>${entry.label}</span><strong>${entry.value}</strong>`;
        summaryEl.appendChild(card);
    }
}

function renderRuns(results) {
    runsEl.innerHTML = '';

    results.forEach((result) => {
        const { metrics } = result;
        const card = document.createElement('article');
        card.className = 'run-card';

        card.innerHTML = `
            <header>
                <h3>Run ${result.run}</h3>
                <small>Seed: ${result.seed ?? '—'}</small>
            </header>
            <div class="metrics-grid">
                ${buildMetric('Final Capital', formatCurrency(metrics.final_capital))}
                ${buildMetric('Total Return', formatPercent(metrics.total_return))}
                ${buildMetric('Annualized Return', formatPercent(metrics.annualized_return))}
                ${buildMetric('Annualized Volatility', formatPercent(metrics.annualized_volatility))}
                ${buildMetric('Sharpe Ratio', metrics.sharpe_ratio.toFixed(2))}
                ${buildMetric('Max Drawdown', formatPercent(metrics.max_drawdown))}
                ${buildMetric('Hit Rate', formatPercent(metrics.hit_rate))}
                ${buildMetric('Average Leverage', metrics.average_leverage.toFixed(2))}
            </div>
        `;

        runsEl.appendChild(card);
    });
}

function buildMetric(label, value) {
    return `<div class="metric"><span>${label}</span><strong>${value}</strong></div>`;
}

async function runBacktest() {
    setStatus('Running backtest...');
    summaryEl.innerHTML = '';
    runsEl.innerHTML = '';

    const payload = {
        code: codeField.value,
        runs: Number(fields.runs.value) || 1,
        parameters: {
            path_length: Number(fields.pathLength.value) || 252,
            mu: Number(fields.mu.value),
            sigma: Number(fields.sigma.value),
            initial_capital: Number(fields.capital.value),
            start_price: Number(fields.startPrice.value),
            transaction_cost: Number(fields.transactionCost.value),
            seed: fields.seed.value ? Number(fields.seed.value) : null,
        },
    };

    try {
        const priceData = parsePriceData(fields.priceData.value || '');
        if (priceData) {
            payload.price_data = priceData;
        }
    } catch (error) {
        setStatus(error.message, true);
        return;
    }

    try {
        const response = await fetch('/api/strategies/run', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });

        if (!response.ok) {
            const detail = await response.json().catch(() => ({}));
            throw new Error(detail.detail || 'Strategy run failed');
        }

        const data = await response.json();
        renderSummary(data.summary);
        renderRuns(data.results);
        setStatus(`Completed ${data.runs} run(s).`);
    } catch (error) {
        setStatus(error.message, true);
    }
}

runForm.addEventListener('submit', (event) => {
    event.preventDefault();
    runBacktest();
});

runButton.addEventListener('click', () => {
    runForm.requestSubmit();
});
