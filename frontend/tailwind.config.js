/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        // Light Creamy Beige Design Tokens (#fdf1e3)
        'surface': '#fdf1e3',                // Main background: requested #fdf1e3
        'surface-dim': '#e8dac8',            // Dimmed warm beige
        'surface-bright': '#fffbf5',         // Highlight cream
        'surface-container-lowest': '#fffaf3', // Card surfaces: warm light cream ivory
        'surface-container-low': '#f9ecdc',    // Secondary card surface / table headers
        'surface-container': '#f4e6d4',       // Input backgrounds, chip containers
        'surface-container-high': '#ede0cd',  // Hover states, active borders
        'surface-container-highest': '#e5d7c3',// Dividers, card boundaries
        'on-surface': '#261F1A',              // Warm espresso charcoal for high contrast
        'on-surface-variant': '#614E45',      // Secondary warm mocha text
        'inverse-surface': '#2B241F',
        'inverse-on-surface': '#fdf1e3',
        'outline': '#9C887A',
        'outline-variant': '#e5d7c3',
        'surface-tint': '#B31B1B',
        'primary': '#B31B1B',                 // Deep crimson red accent
        'on-primary': '#FFFFFF',
        'primary-container': '#D82B2B',
        'on-primary-container': '#FFF6F5',
        'inverse-primary': '#FFB4AB',
        'secondary': '#6B5E55',               // Warm taupe
        'on-secondary': '#FFFFFF',
        'secondary-container': '#f2e4d2',
        'on-secondary-container': '#584C43',
        'tertiary': '#1A56C4',
        'on-tertiary': '#FFFFFF',
        'tertiary-container': '#3B73E8',
        'on-tertiary-container': '#F4F7FF',
        'error': '#BA1A1A',
        'on-error': '#FFFFFF',
        'error-container': '#FFDAD6',
        'on-error-container': '#93000A',
        'primary-fixed': '#FFE6E4',
        'primary-fixed-dim': '#FFC4C0',
        'on-primary-fixed': '#410002',
        'on-primary-fixed-variant': '#93000D',
        'secondary-fixed': '#f4e6d4',
        'secondary-fixed-dim': '#e3d4c0',
        'on-secondary-fixed': '#231B15',
        'on-secondary-fixed-variant': '#4F443B',
        'tertiary-fixed': '#DCE1FF',
        'tertiary-fixed-dim': '#B5C4FF',
        'on-tertiary-fixed': '#00164E',
        'on-tertiary-fixed-variant': '#003BAF',
        'background': '#fdf1e3',
        'on-background': '#261F1A',
        'surface-variant': '#e5d7c3',
        'brand': '#D82B2B',
      },
      borderRadius: {
        DEFAULT: '0.25rem',
        sm: '0.25rem',
        md: '0.375rem',
        lg: '0.5rem',
        xl: '0.75rem',
        full: '9999px',
      },
      spacing: {
        'space-xs': '0.25rem',
        'space-sm': '0.5rem',
        'space-md': '0.75rem',
        'space-lg': '1rem',
        'space-xl': '1.5rem',
        'gutter': '1rem',
        'gutter-desktop': '1.5rem',
        'margin': '1rem',
        'margin-desktop': '2rem',
      },
      fontFamily: {
        'display-lg': ['"Plus Jakarta Sans"', 'sans-serif'],
        'headline-lg': ['"Plus Jakarta Sans"', 'sans-serif'],
        'headline-md': ['"Plus Jakarta Sans"', 'sans-serif'],
        'headline-sm': ['"Plus Jakarta Sans"', 'sans-serif'],
        'metric-xl': ['"Plus Jakarta Sans"', 'sans-serif'],
        'metric-lg': ['"Plus Jakarta Sans"', 'sans-serif'],
        'body-lg': ['Inter', 'sans-serif'],
        'body-md': ['Inter', 'sans-serif'],
        'body-sm': ['Inter', 'sans-serif'],
        'label-md': ['Inter', 'sans-serif'],
        'label-sm': ['Inter', 'sans-serif'],
      },
      fontSize: {
        'display-lg': ['32px', { lineHeight: '40px', letterSpacing: '-0.02em', fontWeight: '700' }],
        'headline-lg': ['24px', { lineHeight: '32px', letterSpacing: '-0.015em', fontWeight: '600' }],
        'headline-md': ['18px', { lineHeight: '26px', letterSpacing: '-0.01em', fontWeight: '600' }],
        'headline-sm': ['15px', { lineHeight: '22px', letterSpacing: '-0.005em', fontWeight: '600' }],
        'metric-xl': ['28px', { lineHeight: '34px', letterSpacing: '-0.02em', fontWeight: '700' }],
        'metric-lg': ['20px', { lineHeight: '28px', letterSpacing: '-0.015em', fontWeight: '600' }],
        'body-lg': ['15px', { lineHeight: '22px', letterSpacing: '-0.005em', fontWeight: '400' }],
        'body-md': ['13px', { lineHeight: '18px', letterSpacing: '0em', fontWeight: '400' }],
        'body-sm': ['12px', { lineHeight: '16px', letterSpacing: '0em', fontWeight: '400' }],
        'label-md': ['12px', { lineHeight: '16px', letterSpacing: '0.01em', fontWeight: '500' }],
        'label-sm': ['11px', { lineHeight: '14px', letterSpacing: '0.02em', fontWeight: '600' }],
      },
    },
  },
  plugins: [],
}
