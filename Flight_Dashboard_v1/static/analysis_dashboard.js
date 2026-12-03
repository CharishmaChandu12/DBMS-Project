const sections = JSON.parse(document.getElementById('analysis-data').textContent);
const teal = '#51BAC5';
const yellow = '#F0CC61';
const lime = '#A5C76C';
const coral = '#EA977E';
const number = new Intl.NumberFormat();

function draw(id, type, data, options = {}, plugins = []) {
    return new Chart(document.getElementById(id), {
        type,
        data,
        plugins,
        options: { responsive: true, maintainAspectRatio: false, ...options },
    });
}

function axis(text, options = {}) {
    return { title: { display: true, text }, ...options };
}

if (typeof Chart === 'undefined') {
    document.getElementById('chart-unavailable').hidden = false;
} else {
    Chart.defaults.color = '#bdc9d9';
    Chart.defaults.borderColor = '#3b485a';

    if (sections.routes?.rows.length) {
        const rows = sections.routes.rows;
        draw('route-chart', 'bar', {
            labels: rows.map(row => `${row.airport_a}–${row.airport_b}`),
            datasets: [
                { label: 'A → B takes longer', backgroundColor: teal,
                  data: rows.map(row => row.diff_min >= 0 ? row.diff_min : null) },
                { label: 'B → A takes longer', backgroundColor: yellow,
                  data: rows.map(row => row.diff_min < 0 ? row.diff_min : null) },
            ],
        }, {
            indexAxis: 'y',
            layout: { padding: { right: 56 } },
            scales: {
                x: axis('A → B minus B → A (minutes)', { stacked: true, grid: { display: false } }),
                y: { stacked: true, grid: { display: false }, ticks: { autoSkip: false, padding: 52 } },
            },
            plugins: { tooltip: { callbacks: { afterLabel: ({ dataIndex }) => {
                const row = rows[dataIndex];
                return [`A → B: ${row.a_to_b_min} min`, `B → A: ${row.b_to_a_min} min`];
            } } } },
        }, [{
            id: 'airportPairLabels',
            afterDatasetsDraw(chart) {
                const { ctx, chartArea, scales } = chart;
                ctx.save();
                ctx.fillStyle = '#d8e7f5';
                ctx.font = 'bold 12px Arial';
                ctx.textBaseline = 'bottom';
                ctx.fillText('Airport Pair', scales.y.left, chartArea.top - 4);

                ctx.font = '12px Arial';
                ctx.textBaseline = 'middle';
                chart.data.datasets.forEach((dataset, datasetIndex) => {
                    if (!chart.isDatasetVisible(datasetIndex)) return;
                    chart.getDatasetMeta(datasetIndex).data.forEach((bar, index) => {
                        const difference = dataset.data[index];
                        if (difference == null) return;
                        ctx.textAlign = difference < 0 ? 'right' : 'left';
                        const offset = difference < 0 ? -6 : 6;
                        ctx.fillText(`${number.format(Math.abs(difference))} min`, bar.x + offset, bar.y);
                    });
                });
                ctx.restore();
            },
        }]);
    }

    if (sections.fleet?.rows.length) {
        const byCarrier = new Map();
        for (const row of sections.fleet.rows) {
            if (!byCarrier.has(row.carrier_code)) byCarrier.set(row.carrier_code, []);
            byCarrier.get(row.carrier_code).push(row);
        }
        const selector = document.getElementById('fleet-carrier');
        const options = Array.from(byCarrier, ([code, rows]) => ({
            code,
            label: rows[0].carrier_name ? `${rows[0].carrier_name} (${code})` : code,
        })).sort((a, b) => a.label.localeCompare(b.label));
        for (const { code, label } of options) {
            selector.add(new Option(label, code));
        }
        if (byCarrier.has('MQ')) selector.value = 'MQ';

        const noLegend = { legend: { display: false } };
        const share = draw('fleet-share', 'line', {
            datasets: [{ data: [], borderColor: lime, pointRadius: 0, pointHitRadius: 8 }],
        }, { scales: {
            x: axis('Number of Aircraft included (most-used first)', { type: 'linear', min: 0 }),
            y: axis('Cumulative share of departures', {
                min: 0, max: 100, ticks: { callback: value => `${value}%` },
            }),
        }, plugins: {
            ...noLegend, tooltip: { callbacks: { label: ({ parsed }) => `${parsed.y}% of departures` } },
        } });
        const rank = draw('fleet-rank', 'bar', {
            labels: [], datasets: [{ label: 'Departures', data: [], backgroundColor: [] }],
        }, {
            indexAxis: 'y',
            layout: { padding: { top: 24, left: 115, right: 64 } },
            scales: {
                x: axis('Departures', { beginAtZero: true }),
                y: { ticks: { display: false } },
            },
            plugins: noLegend,
        }, [{
            id: 'aircraftRankLabels',
            afterDatasetsDraw(chart) {
                const { ctx, chartArea: { left, top } } = chart;
                ctx.save();
                ctx.fillStyle = '#d8e7f5';
                ctx.font = 'bold 12px Arial';
                ctx.textBaseline = 'middle';
                ctx.fillText('Rank', left - 110, top - 12);
                ctx.fillText('Tail Number', left - 64, top - 12);

                ctx.font = '12px Arial';
                chart.getDatasetMeta(0).data.forEach((bar, index) => {
                    const row = chart.data.datasets[0].data[index];
                    ctx.fillText(row.rank, left - 110, bar.y);
                    ctx.fillText(row.tailNumber, left - 64, bar.y);
                    ctx.fillText(number.format(row.departures), bar.x + 6, bar.y);
                });
                ctx.restore();
            },
        }]);

        function showCarrier() {
            const fleet = byCarrier.get(selector.value);
            const top = fleet.slice(0, 20);
            share.data.datasets[0].data = [{ x: 0, y: 0 }, ...fleet.map(row => ({
                x: row.aircraft_position, y: row.cumulative_departure_pct,
            }))];
            rank.data.labels = top.map(row => row.tail_number);
            rank.data.datasets[0].data = top.map(row => ({
                x: row.departures,
                y: row.tail_number,
                departures: row.departures,
                rank: row.aircraft_position,
                tailNumber: row.tail_number,
            }));
            rank.data.datasets[0].backgroundColor = top.map((row, index) => {
                const fraction = index / Math.max(1, top.length - 1);
                return `hsl(${206 - 22 * fraction}, ${48 + 9 * fraction}%, ${39 + 25 * fraction}%)`;
            });
            share.update();
            rank.update();
        }
        selector.addEventListener('change', showCarrier);
        showCarrier();
    }

    const dailyForm = document.getElementById('daily-filters');
    if (document.getElementById('daily-chart')) {
        const status = document.getElementById('daily-status');
        const plot = document.getElementById('daily-plot');
        let rows = sections.daily.rows;
        let chart;

        function showStatus(message) {
            status.textContent = message;
            status.hidden = !message;
        }

        function showLoadError(message) {
            showStatus(rows.length ? `${message} Showing the previous results.` : message);
        }

        function renderDaily() {
            if (plot) plot.hidden = rows.length === 0;
            if (rows.length === 0) return;

            const data = {
                labels: rows.map(row => row.FL_DATE),
                datasets: [{
                    label: 'Total flights', data: rows.map(row => row.flights),
                    borderColor: coral, pointRadius: 0,
                }],
            };
            if (chart) {
                chart.data = data;
                chart.update();
            } else {
                chart = draw('daily-chart', 'line', data, {
                    interaction: { mode: 'index', intersect: false },
                    scales: { x: axis('Flight date', { ticks: { maxTicksLimit: 7 } }),
                              y: axis('Total flights', { beginAtZero: true }) },
                    plugins: { tooltip: { callbacks: { afterLabel: ({ dataIndex }) => {
                        const cancelled = rows[dataIndex].cancelled;
                        return `Cancelled: ${cancelled == null ? 'Unavailable' : number.format(cancelled)}`;
                    } } } },
                });
            }
        }

        renderDaily();
        dailyForm?.addEventListener('submit', async event => {
            const controls = Array.from(dailyForm.elements);
            event.preventDefault();
            const url = new URL(dailyForm.dataset.endpoint, window.location.href);
            url.search = new URLSearchParams(new FormData(dailyForm));
            controls.forEach(control => { control.disabled = true; });
            showStatus('Loading daily flights…');
            try {
                const response = await fetch(url);
                const result = await response.json();
                if (!response.ok) {
                    showLoadError(result.error || 'Could not load daily flights.');
                    return;
                }
                rows = result.rows;
                for (const field of ['carrier', 'start_date', 'end_date']) {
                    dailyForm.elements.namedItem(field).value = result[field];
                }
                renderDaily();
                showStatus(rows.length ? '' : 'No records match this query.');
            } catch {
                showLoadError('Could not load daily flights. Try applying the filters again.');
            } finally {
                controls.forEach(control => { control.disabled = false; });
            }
        });
    }

    function barGradient(start, end) {
        return ({ chart, datasetIndex, parsed, type }) => {
            if (type !== 'data' || !parsed || !chart.chartArea) return start;

            const scale = chart.getDatasetMeta(datasetIndex).vScale;
            const base = scale.getBasePixel();
            const value = scale.getPixelForValue(parsed[scale.axis]);
            if (!Number.isFinite(value) || value === base) return start;

            const gradient = scale.axis === 'x'
                ? chart.ctx.createLinearGradient(base, 0, value, 0)
                : chart.ctx.createLinearGradient(0, base, 0, value);
            gradient.addColorStop(0, start);
            gradient.addColorStop(1, end);
            return gradient;
        };
    }

    const mintBlue = barGradient('#5294E5', '#78CEBA');

    if (sections.departures?.rows.length) {
        const rows = sections.departures.rows;
        draw('departures-chart', 'bar', {
            labels: rows.map(row => row.airport_code),
            datasets: [{ label: 'Departures', data: rows.map(row => row.total_departures), backgroundColor: barGradient('#F58990', '#E8AC58') }],
        }, {
            indexAxis: 'y', scales: { x: axis('Departures', { beginAtZero: true }) },
            plugins: { legend: { display: false }, tooltip: { callbacks: {
                afterTitle: ([{ dataIndex }]) =>
                    [rows[dataIndex].city_name, rows[dataIndex].state_code].filter(Boolean).join(', '),
            } } },
        });
    }

    if (document.getElementById('monthly-chart')) {
        const months = sections.monthly.rows.filter(row => row.month_name !== 'All Months')
            .sort((a, b) => a.month_order - b.month_order);
        draw('monthly-chart', 'bar', {
            labels: months.map(row => row.month_name),
            datasets: [
                { label: 'Total flights', data: months.map(row => row.total_flights),
                  backgroundColor: mintBlue, yAxisID: 'y' },
                { label: 'Cancelled', data: months.map(row => row.cancelled_flights),
                  backgroundColor: barGradient('#F58990', '#E8AC58'), yAxisID: 'disruptions' },
                { label: 'Diverted', data: months.map(row => row.diverted_flights),
                  backgroundColor: barGradient('#7556EA', '#D876AD'), yAxisID: 'disruptions' },
            ],
        }, { scales: {
            y: axis('Total flights', { beginAtZero: true }),
            disruptions: axis('Cancellations and diversions', {
                type: 'linear', position: 'right', beginAtZero: true, grid: { drawOnChartArea: false },
            }),
        } });
    }
}
