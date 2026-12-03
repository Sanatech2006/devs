window.tailwind = window.tailwind || {};
window.tailwind.config = {
    theme: {
        extend: {
            fontFamily: {
                sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
                mono: ['"JetBrains Mono"', 'monospace'],
            },
            colors: {
                brand: {
                    50: '#eff6ff',
                    100: '#dbeafe',
                    200: '#bfdbfe',
                    300: '#93c5fd',
                    400: '#60a5fa',
                    500: '#3b82f6',
                    600: '#2563eb',
                    700: '#1d4ed8',
                    800: '#1e40af',
                    900: '#1e3a8a',
                },
                warm: {
                    50: '#fffaf5',
                    100: '#fff3e8',
                    200: '#ffe4cc',
                    300: '#ffd0a6',
                    400: '#fb923c',
                    500: '#f97316',
                    600: '#ea580c',
                    700: '#c2410c',
                },
                lot: '#059669',
                mot: '#d97706',
                hot: '#7c3aed',
            },
            boxShadow: {
                'soft': '0 8px 30px rgba(0, 0, 0, 0.04)',
                'glow-brand': '0 10px 25px -5px rgba(37, 99, 235, 0.25)',
                'glow-warm': '0 10px 25px -5px rgba(249, 115, 22, 0.25)',
            }
        }
    }
};
