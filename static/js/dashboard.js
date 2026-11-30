/**
 * Hospital Management System - Dashboard Interactive Scripts
 * Handles mobile sidebar toggle, tab switching, and Chart.js visualizations.
 */

document.addEventListener('DOMContentLoaded', function () {
    // -------------------------------------------------------------
    // 1. Mobile Sidebar Toggle
    // -------------------------------------------------------------
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebar = document.getElementById('dashboardSidebar');
    const sidebarOverlay = document.getElementById('sidebarOverlay');

    if (sidebarToggle && sidebar && sidebarOverlay) {
        sidebarToggle.addEventListener('click', function () {
            sidebar.classList.toggle('show');
            sidebarOverlay.classList.toggle('show');
        });

        sidebarOverlay.addEventListener('click', function () {
            sidebar.classList.remove('show');
            sidebarOverlay.classList.remove('show');
        });
    }

    // -------------------------------------------------------------
    // 2. In-Page Tab / Section Switching from Sidebar Links
    // -------------------------------------------------------------
    const navLinks = document.querySelectorAll('.sidebar-nav .nav-link[data-target]');
    navLinks.forEach(link => {
        link.addEventListener('click', function (e) {
            const targetId = this.getAttribute('data-target');
            if (targetId) {
                e.preventDefault();

                // Highlight active link
                navLinks.forEach(l => l.classList.remove('active'));
                this.classList.add('active');

                // Switch section visibility
                const sections = document.querySelectorAll('.dashboard-section');
                sections.forEach(s => s.classList.add('d-none'));

                const targetSection = document.getElementById(targetId);
                if (targetSection) {
                    targetSection.classList.remove('d-none');
                }

                // Close mobile sidebar if open
                if (sidebar && sidebar.classList.contains('show')) {
                    sidebar.classList.remove('show');
                    if (sidebarOverlay) sidebarOverlay.classList.remove('show');
                }
            }
        });
    });

    // -------------------------------------------------------------
    // 3. Admin Charts Initialization (Chart.js)
    // -------------------------------------------------------------
    initAdminCharts();
});

function initAdminCharts() {
    // Monthly Appointments Chart
    const apptCanvas = document.getElementById('monthlyAppointmentsChart');
    if (apptCanvas && window.Chart) {
        const labels = JSON.parse(apptCanvas.getAttribute('data-labels') || '[]');
        const data = JSON.parse(apptCanvas.getAttribute('data-values') || '[]');

        new Chart(apptCanvas, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Appointments',
                    data: data,
                    backgroundColor: 'rgba(0, 168, 150, 0.75)',
                    borderColor: '#00a896',
                    borderWidth: 1.5,
                    borderRadius: 6,
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: '#0a1f33',
                        padding: 10,
                        titleFont: { size: 13, weight: 'bold' },
                        bodyFont: { size: 12 },
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { stepSize: 1, color: '#64748b' },
                        grid: { color: '#f1f5f9' }
                    },
                    x: {
                        ticks: { color: '#64748b' },
                        grid: { display: false }
                    }
                }
            }
        });
    }

    // Monthly Revenue Chart
    const revCanvas = document.getElementById('monthlyRevenueChart');
    if (revCanvas && window.Chart) {
        const labels = JSON.parse(revCanvas.getAttribute('data-labels') || '[]');
        const data = JSON.parse(revCanvas.getAttribute('data-values') || '[]');

        new Chart(revCanvas, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Revenue (₹)',
                    data: data,
                    borderColor: '#0d6efd',
                    backgroundColor: 'rgba(13, 110, 253, 0.1)',
                    borderWidth: 2.5,
                    tension: 0.35,
                    fill: true,
                    pointBackgroundColor: '#0d6efd',
                    pointBorderColor: '#ffffff',
                    pointBorderWidth: 2,
                    pointRadius: 4,
                    pointHoverRadius: 6,
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: '#0a1f33',
                        padding: 10,
                        callbacks: {
                            label: function (context) {
                                return ' Revenue: ₹' + context.parsed.y.toLocaleString();
                            }
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            color: '#64748b',
                            callback: function (val) { return '₹' + val; }
                        },
                        grid: { color: '#f1f5f9' }
                    },
                    x: {
                        ticks: { color: '#64748b' },
                        grid: { display: false }
                    }
                }
            }
        });
    }
}
