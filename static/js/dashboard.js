document.addEventListener('DOMContentLoaded', function () {
    const chartsContainer = document.getElementById('dashboardChartsContainer');
    if (!chartsContainer) return;

    fetch('/dashboard/api/charts/')
        .then(res => res.json())
        .then(data => {
            renderSalesChart(data.daily_sales);
            renderColorRatioChart(data.color_ratio);
            renderPaymentMethodsChart(data.payment_methods);
            renderPopularServicesChart(data.popular_services);
        })
        .catch(err => console.error('Failed to load chart data:', err));

    function renderSalesChart(sales) {
        const ctx = document.getElementById('dailySalesChart');
        if (!ctx) return;
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: sales.labels,
                datasets: [
                    {
                        label: 'Revenue (₹)',
                        data: sales.revenue,
                        borderColor: '#4f46e5',
                        backgroundColor: 'rgba(79, 70, 229, 0.1)',
                        fill: true,
                        tension: 0.35,
                        yAxisID: 'y'
                    },
                    {
                        label: 'Orders Count',
                        data: sales.orders,
                        borderColor: '#06b6d4',
                        backgroundColor: '#06b6d4',
                        type: 'bar',
                        yAxisID: 'y1',
                        borderRadius: 6
                    }
                ]
            },
            options: {
                responsive: true,
                interaction: { mode: 'index', intersect: false },
                scales: {
                    y: {
                        type: 'linear',
                        display: true,
                        position: 'left',
                        title: { display: true, text: 'Revenue (₹)' }
                    },
                    y1: {
                        type: 'linear',
                        display: true,
                        position: 'right',
                        grid: { drawOnChartArea: false },
                        title: { display: true, text: 'Orders' }
                    }
                }
            }
        });
    }

    function renderColorRatioChart(colorData) {
        const ctx = document.getElementById('colorRatioChart');
        if (!ctx) return;
        new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: colorData.labels,
                datasets: [{
                    data: colorData.data.length && (colorData.data[0] || colorData.data[1]) ? colorData.data : [1, 0],
                    backgroundColor: ['#1e293b', '#6366f1']
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { position: 'bottom' }
                }
            }
        });
    }

    function renderPaymentMethodsChart(pmData) {
        const ctx = document.getElementById('paymentMethodChart');
        if (!ctx) return;
        new Chart(ctx, {
            type: 'pie',
            data: {
                labels: pmData.labels,
                datasets: [{
                    data: pmData.data.length && pmData.data.some(v => v > 0) ? pmData.data : [1, 1, 1],
                    backgroundColor: ['#4f46e5', '#10b981', '#f59e0b']
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { position: 'bottom' }
                }
            }
        });
    }

    function renderPopularServicesChart(srvData) {
        const ctx = document.getElementById('popularServicesChart');
        if (!ctx) return;
        new Chart(ctx, {
            type: 'bar',
            data: {
                labels: srvData.labels,
                datasets: [{
                    label: 'Times Ordered',
                    data: srvData.data,
                    backgroundColor: ['#8b5cf6', '#ec4899', '#f97316'],
                    borderRadius: 8
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }
});
