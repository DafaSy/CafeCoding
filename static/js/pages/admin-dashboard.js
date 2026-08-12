(() => {
    const canvas = document.querySelector("[data-admin-dashboard-chart]");
    const metrics = Array.isArray(window.adminDashboardMetrics) ? window.adminDashboardMetrics : [];

    if (!canvas || !metrics.length || typeof Chart === "undefined") return;

    const existingChart = Chart.getChart(canvas);
    if (existingChart) existingChart.destroy();

    const context = canvas.getContext("2d");
    const gradient = context.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, "rgba(77, 145, 255, .94)");
    gradient.addColorStop(1, "rgba(119, 88, 221, .58)");

    new Chart(context, {
        type: "bar",
        data: {
            labels: metrics.map((metric) => metric.label),
            datasets: [{
                label: "Jumlah data",
                data: metrics.map((metric) => Number(metric.value) || 0),
                backgroundColor: metrics.map((metric) => metric.color || gradient),
                borderRadius: 8,
                borderSkipped: false,
                maxBarThickness: 46,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 650, easing: "easeOutQuart" },
            plugins: {
                legend: { display: false },
                tooltip: {
                    displayColors: false,
                    padding: 11,
                    backgroundColor: "#17253e",
                    titleFont: { family: "Manrope", size: 12, weight: "700" },
                    bodyFont: { family: "Manrope", size: 11 },
                    callbacks: { label: (item) => `${item.formattedValue} data tercatat` },
                },
            },
            scales: {
                x: {
                    grid: { display: false },
                    border: { display: false },
                    ticks: { color: "#71819a", font: { family: "Manrope", size: 11, weight: "700" } },
                },
                y: {
                    beginAtZero: true,
                    grace: "12%",
                    border: { display: false },
                    grid: { color: "rgba(122, 143, 176, .13)", drawTicks: false },
                    ticks: { precision: 0, padding: 10, color: "#91a0b4", font: { family: "DM Mono", size: 10 } },
                },
            },
        },
    });
})();
