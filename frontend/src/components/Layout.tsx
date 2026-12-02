import React, { useState, useEffect } from 'react';
import { NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom';
import { api, getAuthToken, setAuthToken, type HealthResponse } from '../services/api';
import { LoginModal } from './LoginModal';

export const Layout: React.FC = () => {
  const [isDark, setIsDark] = useState<boolean>(() => {
    return localStorage.getItem('teleguard_theme') === 'dark';
  });

  const [isCollapsed, setIsCollapsed] = useState<boolean>(() => {
    const saved = localStorage.getItem('teleguard_sidebar_collapsed');
    if (saved !== null) return saved === 'true';
    return window.innerWidth < 1024;
  });

  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCircle, setSelectedCircle] = useState('Pan-India');
  const [isCircleMenuOpen, setIsCircleMenuOpen] = useState(false);
  const [healthStatus, setHealthStatus] = useState<'connected' | 'disconnected' | 'checking'>('checking');
  const [healthMeta, setHealthMeta] = useState<HealthResponse | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(() => Boolean(getAuthToken()));
  const [authExpired, setAuthExpired] = useState<boolean>(false);
  const [authVersion, setAuthVersion] = useState<number>(0);
  const [currentUser, setCurrentUser] = useState<{ username: string; role: string } | null>(null);
  const [isProfileMenuOpen, setIsProfileMenuOpen] = useState<boolean>(false);
  const navigate = useNavigate();
  const location = useLocation();

  const checkBackendHealth = async () => {
    setHealthStatus('checking');
    try {
      const res = await api.checkHealth();
      if (res.status === 'healthy') {
        setHealthStatus('connected');
        setHealthMeta(res);
      } else {
        setHealthStatus('disconnected');
      }
    } catch {
      setHealthStatus('disconnected');
    }
  };

  useEffect(() => {
    checkBackendHealth();
    const interval = setInterval(checkBackendHealth, 30000);
    return () => clearInterval(interval);
  }, []);

  // Track session expiration / logout events and verify existing token
  useEffect(() => {
    const handleAuthExpired = () => {
      setIsAuthenticated(false);
      setCurrentUser(null);
      setAuthExpired(true);
    };
    const handleLoggedOut = () => {
      setIsAuthenticated(false);
      setCurrentUser(null);
      setAuthExpired(false);
    };

    window.addEventListener('teleguard:auth-expired', handleAuthExpired);
    window.addEventListener('teleguard:logged-out', handleLoggedOut);

    if (getAuthToken()) {
      api
        .getCurrentUser()
        .then((user) => {
          setCurrentUser(user);
          setIsAuthenticated(true);
        })
        .catch(() => {
          setAuthToken(null);
          setIsAuthenticated(false);
        });
    }

    return () => {
      window.removeEventListener('teleguard:auth-expired', handleAuthExpired);
      window.removeEventListener('teleguard:logged-out', handleLoggedOut);
    };
  }, []);

  const handleLoginSuccess = (user: { username: string; role: string }) => {
    setCurrentUser(user);
    setIsAuthenticated(true);
    setAuthExpired(false);
    setAuthVersion((v) => v + 1);
  };

  const handleLogout = async () => {
    setIsProfileMenuOpen(false);
    await api.logout();
  };

  // Dark mode class toggle
  useEffect(() => {
    if (isDark) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('teleguard_theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('teleguard_theme', 'light');
    }
  }, [isDark]);

  // Collapsed persistence
  useEffect(() => {
    localStorage.setItem('teleguard_sidebar_collapsed', String(isCollapsed));
  }, [isCollapsed]);

  // Auto-collapse and responsive layout tracking
  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth < 1024) {
        setIsCollapsed(true);
      }
      if (window.innerWidth >= 768) {
        setIsMobileOpen(false);
      }
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const toggleSidebar = () => {
    if (window.innerWidth < 768) {
      setIsMobileOpen((prev) => !prev);
    } else {
      setIsCollapsed((prev) => !prev);
    }
  };

  const toggleTheme = () => {
    setIsDark((prev) => !prev);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      navigate(`/customers?search=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  const navItems = [
    { label: 'Overview', path: '/', icon: 'dashboard' },
    { label: 'Churn Analytics', path: '/analytics', icon: 'analytics' },
    { label: 'Risk Analysis', path: '/risk-analysis', icon: 'warning' },
    { label: 'Customer Management', path: '/customers', icon: 'group' },
    { label: 'Churn Prediction', path: '/predict', icon: 'trending_up' },
    { label: 'Retention Recommendations', path: '/recommendations', icon: 'lightbulb' },
    { label: 'Model Performance', path: '/model-performance', icon: 'speed' },
  ];

  const circles = [
    'Pan-India',
    'Delhi NCR',
    'Mumbai Metro',
    'Karnataka & Bangalore',
    'Tamil Nadu & Chennai',
    'Maharashtra & Goa',
    'Hyderabad & AP',
  ];

  const sidebarWidthClass = isCollapsed ? 'md:w-[72px]' : 'md:w-64';
  const headerLeftClass = isCollapsed ? 'md:left-[72px]' : 'md:left-64';
  const mainPaddingClass = isCollapsed ? 'md:pl-[72px]' : 'md:pl-64';

  return (
    <div className="min-h-screen bg-surface font-body-md text-body-md text-on-surface">
      {/* Mobile Drawer Backdrop */}
      {isMobileOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 md:hidden backdrop-blur-xs transition-opacity"
          onClick={() => setIsMobileOpen(false)}
          aria-label="Close navigation overlay"
        />
      )}

      {/* SIDEBAR NAVIGATION (Desktop Rail/Expanded + Mobile Off-Canvas Drawer) */}
      <aside
        className={`fixed left-0 top-0 h-full bg-surface-container-lowest border-r border-surface-variant z-50 flex flex-col justify-between transition-all duration-300 ease-in-out select-none shadow-xs ${
          isMobileOpen
            ? 'w-64 translate-x-0 shadow-2xl'
            : `-translate-x-full md:translate-x-0 ${sidebarWidthClass}`
        }`}
      >
        <div className="flex flex-col">
          {/* Brand Header */}
          <div
            className={`h-16 flex items-center border-b border-surface-variant transition-all duration-300 ${
              isCollapsed && !isMobileOpen ? 'md:justify-center px-2' : 'justify-between px-space-lg'
            }`}
          >
            <div className="flex items-center gap-space-md overflow-hidden">
              <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center shrink-0 shadow-sm">
                <span className="material-symbols-outlined text-on-primary text-[20px]">waves</span>
              </div>
              {(!isCollapsed || isMobileOpen) && (
                <div className="flex flex-col transition-opacity duration-200">
                  <span className="font-headline-sm text-headline-sm text-on-surface leading-none font-bold tracking-tight">
                    TeleGuard
                  </span>
                  <span className="font-label-sm text-label-sm text-secondary mt-0.5 tracking-wider uppercase font-semibold text-[10px]">
                    Enterprise AI
                  </span>
                </div>
              )}
            </div>

            {/* Sidebar toggle button (visible when expanded or on mobile) */}
            {(!isCollapsed || isMobileOpen) && (
              <button
                onClick={toggleSidebar}
                title="Close Navigation"
                aria-label="Close Navigation"
                className="w-7 h-7 rounded hover:bg-surface-container flex items-center justify-center text-secondary hover:text-on-surface transition-colors"
              >
                <span className="material-symbols-outlined text-[18px]">
                  {isMobileOpen ? 'close' : 'menu_open'}
                </span>
              </button>
            )}
          </div>

          {/* Navigation Items */}
          <nav className="flex flex-col gap-1.5 px-2 py-4">
            {navItems.map((item) => {
              const isActive =
                item.path === '/'
                  ? location.pathname === '/' || location.pathname === '/overview'
                  : location.pathname.startsWith(item.path);

              return (
                <div key={item.path} className="relative group">
                  <NavLink
                    to={item.path}
                    onClick={() => {
                      if (window.innerWidth < 768) {
                        setIsMobileOpen(false);
                      }
                    }}
                    className={`flex items-center rounded-lg transition-all text-[13px] ${
                      isCollapsed && !isMobileOpen
                        ? 'justify-center w-full py-2.5 px-0'
                        : 'gap-3 px-3.5 py-2'
                    } ${
                      isActive
                        ? 'bg-primary-fixed text-primary font-semibold border-l-4 border-primary'
                        : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface'
                    }`}
                  >
                    <span
                      className={`material-symbols-outlined text-[20px] shrink-0 ${
                        isActive ? 'text-primary' : 'text-secondary group-hover:text-on-surface'
                      }`}
                    >
                      {item.icon}
                    </span>
                    {(!isCollapsed || isMobileOpen) && <span className="truncate">{item.label}</span>}
                  </NavLink>

                  {/* Floating Tooltip in Collapsed State */}
                  {isCollapsed && !isMobileOpen && (
                    <div className="absolute left-[76px] top-1/2 -translate-y-1/2 px-2.5 py-1 bg-neutral-900 text-white text-[12px] font-medium rounded shadow-md whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity z-50">
                      {item.label}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>
        </div>

        {/* Bottom Status & Engine Metadata */}
        <div className="p-3 border-t border-surface-variant">
          {isCollapsed && !isMobileOpen ? (
            <div className="relative group flex justify-center py-2">
              <button
                onClick={toggleSidebar}
                title="Expand Navigation Sidebar"
                aria-label="Expand Navigation"
                className="w-8 h-8 rounded-lg bg-surface-container-low hover:bg-surface-container flex items-center justify-center text-secondary hover:text-on-surface transition-colors"
              >
                <span className="material-symbols-outlined text-[18px]">chevron_right</span>
              </button>
              <div className="absolute left-[76px] top-1/2 -translate-y-1/2 px-2.5 py-1 bg-neutral-900 text-white text-[12px] font-medium rounded shadow-md whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity z-50">
                Expand Sidebar
              </div>
            </div>
          ) : (
            <div className="p-2.5 rounded-lg bg-surface-container-low border border-surface-variant flex flex-col gap-1 text-[11px]">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-secondary uppercase text-[10px]">XGBoost Engine</span>
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              </div>
              <div className="font-bold text-on-surface text-[12px]">v2.0 Active (p ≥ 0.60)</div>
              <div className="text-secondary text-[10px]">Trained on 7,043 Records</div>
            </div>
          )}
        </div>
      </aside>

      {/* TOP HEADER */}
      <header
        className={`fixed top-0 right-0 left-0 ${headerLeftClass} h-16 bg-surface-container-lowest border-b border-surface-variant z-40 px-3 sm:px-6 flex items-center justify-between gap-2 sm:gap-4 transition-all duration-300 ease-in-out`}
      >
        {/* Left Section: Sidebar Toggle & Breadcrumb */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <button
            onClick={toggleSidebar}
            title={isMobileOpen ? 'Close Menu' : isCollapsed ? 'Expand Navigation Sidebar' : 'Collapse Navigation Sidebar'}
            aria-label="Toggle Sidebar"
            className="w-8 h-8 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-low flex items-center justify-center text-secondary hover:text-on-surface transition-colors"
          >
            <span className="material-symbols-outlined text-[18px]">
              {isMobileOpen ? 'close' : isCollapsed ? 'menu' : 'menu_open'}
            </span>
          </button>

          <div className="hidden sm:flex items-center gap-1.5 sm:gap-2">
            <span className="text-[12px] font-semibold text-secondary uppercase tracking-wider hidden lg:inline">
              TeleGuard NOC
            </span>
            <span className="text-secondary text-sm hidden lg:inline">/</span>
            <span className="text-[13px] font-semibold text-on-surface">
              {navItems.find((item) =>
                item.path === '/'
                  ? location.pathname === '/' || location.pathname === '/overview'
                  : location.pathname.startsWith(item.path)
              )?.label || 'Console'}
            </span>
          </div>
        </div>

        {/* Right Section: Global Search, Filters, Dark Mode & Profile */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          {/* Global Search Input */}
          <form onSubmit={handleSearchSubmit} className="relative w-28 xs:w-36 sm:w-44 md:w-48 lg:w-64">
            <span className="material-symbols-outlined text-[16px] sm:text-[18px] text-secondary absolute left-2.5 sm:left-3 top-1/2 -translate-y-1/2">
              search
            </span>
            <input
              className="w-full h-8 sm:h-9 pl-7 sm:pl-9 pr-2 sm:pr-3 rounded-lg bg-surface-container-lowest border border-surface-variant font-body-md text-on-surface placeholder:text-secondary focus:outline-none focus:border-primary transition-colors text-[12px] sm:text-[13px]"
              placeholder="Search ID..."
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </form>

          {/* Circle / Region Selector (Hidden on Mobile/Tablet to prioritize core controls) */}
          <div className="relative hidden lg:block">
            <button
              className="h-9 px-3 rounded-lg bg-surface-container-lowest border border-surface-variant flex items-center gap-1.5 font-label-md text-[12px] text-on-surface hover:bg-surface-container-low transition-colors"
              type="button"
              onClick={() => setIsCircleMenuOpen(!isCircleMenuOpen)}
            >
              <span className="text-secondary">Region:</span>
              <span className="font-medium">{selectedCircle}</span>
              <span className="material-symbols-outlined text-[18px] text-secondary">expand_more</span>
            </button>

            {isCircleMenuOpen && (
              <div className="absolute right-0 mt-1 w-52 bg-surface-container-lowest border border-surface-variant rounded-lg shadow-lg py-1 z-50">
                {circles.map((c) => (
                  <button
                    key={c}
                    onClick={() => {
                      setSelectedCircle(c);
                      setIsCircleMenuOpen(false);
                    }}
                    className={`w-full text-left px-3 py-1.5 text-[12px] hover:bg-surface-container-low flex items-center justify-between ${
                      selectedCircle === c ? 'text-primary font-semibold bg-surface-container-low' : 'text-on-surface'
                    }`}
                  >
                    <span>{c}</span>
                    {selectedCircle === c && (
                      <span className="material-symbols-outlined text-[16px] text-primary">check</span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Live Backend Connection Indicator */}
          <button
            type="button"
            onClick={checkBackendHealth}
            title={
              healthStatus === 'connected'
                ? `FastAPI Live • ${healthMeta?.model_type || 'XGBClassifier'} • Threshold: ${healthMeta?.threshold || 0.6} • Click to re-check`
                : healthStatus === 'checking'
                ? 'Verifying FastAPI connection...'
                : 'FastAPI Offline - Click to Retry'
            }
            className={`h-8 sm:h-9 px-2 sm:px-3 rounded-lg border flex items-center gap-1.5 sm:gap-2 font-label-md text-[11px] sm:text-[12px] transition-colors shrink-0 ${
              healthStatus === 'connected'
                ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-300 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300'
                : healthStatus === 'checking'
                ? 'bg-amber-50 dark:bg-amber-950/40 border-amber-300 dark:border-amber-800 text-amber-800 dark:text-amber-300'
                : 'bg-red-50 dark:bg-red-950/40 border-red-300 dark:border-red-800 text-red-800 dark:text-red-300'
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                healthStatus === 'connected'
                  ? 'bg-emerald-600 animate-pulse'
                  : healthStatus === 'checking'
                  ? 'bg-amber-600 animate-ping'
                  : 'bg-red-600'
              }`}
            />
            <span className="font-semibold hidden lg:inline">
              {healthStatus === 'connected' ? 'Connected' : healthStatus === 'checking' ? 'Checking' : 'Disconnected'}
            </span>
          </button>

          {/* Theme Toggle Button */}
          <div className="flex items-center gap-1 p-0.5 rounded-full bg-surface-container-low border border-surface-variant shrink-0">
            <button
              aria-label="Toggle Dark/Light Mode"
              className="relative flex items-center justify-between w-12 sm:w-14 h-7 px-1 sm:px-1.5 rounded-full bg-surface-container-highest transition-colors cursor-pointer focus:outline-none"
              onClick={toggleTheme}
              type="button"
            >
              <span
                className={`material-symbols-outlined text-[14px] sm:text-[16px] z-10 transition-opacity ${
                  isDark ? 'text-secondary opacity-40' : 'text-on-surface'
                }`}
              >
                light_mode
              </span>
              <span
                className={`material-symbols-outlined text-[13px] sm:text-[15px] z-10 transition-opacity ${
                  isDark ? 'text-on-surface' : 'text-secondary opacity-40'
                }`}
              >
                dark_mode
              </span>
              <span
                className={`theme-toggle-knob absolute left-1 top-1 w-5 h-5 rounded-full bg-surface-container-lowest shadow-sm transition-transform duration-200 ease-out ${
                  isDark ? 'translate-x-5 sm:translate-x-7' : 'translate-x-0'
                }`}
              />
            </button>
          </div>

          {/* Profile Badge & Session Menu */}
          <div className="relative flex items-center pl-1 sm:pl-2 border-l border-surface-variant shrink-0">
            <button
              type="button"
              onClick={() => setIsProfileMenuOpen((prev) => !prev)}
              title={currentUser ? `${currentUser.username} (${currentUser.role})` : 'Account'}
              aria-label="Account Menu"
              className="w-7 h-7 sm:w-8 sm:h-8 rounded-full bg-primary flex items-center justify-center text-on-primary font-bold text-[12px] sm:text-[13px] hover:opacity-90 transition-opacity"
            >
              <span className="material-symbols-outlined text-[16px] sm:text-[18px]">person</span>
            </button>

            {isProfileMenuOpen && isAuthenticated && (
              <div className="absolute right-0 top-10 w-48 bg-surface-container-lowest border border-surface-variant rounded-lg shadow-lg py-1.5 z-50">
                <div className="px-3 py-1.5 border-b border-surface-variant">
                  <div className="text-[12px] font-semibold text-on-surface truncate">
                    {currentUser?.username || 'Authenticated User'}
                  </div>
                  <div className="text-[10px] uppercase tracking-wider text-secondary">
                    Role: {currentUser?.role || 'admin'}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="w-full text-left px-3 py-2 text-[12px] text-primary hover:bg-surface-container-low flex items-center gap-2 font-medium"
                >
                  <span className="material-symbols-outlined text-[16px]">logout</span>
                  <span>Sign Out</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* MAIN VIEWPORT WITH RESPONSIVE PADDING */}
      <main
        className={`relative pt-16 bg-surface min-h-screen w-full px-3 sm:px-6 py-6 transition-all duration-300 ease-in-out ${mainPaddingClass}`}
      >
        {isAuthenticated ? (
          <Outlet key={authVersion} />
        ) : (
          <div className="flex items-center justify-center min-h-[60vh] text-secondary text-[13px]">
            Authentication required to view dashboard telemetry.
          </div>
        )}
      </main>

      {!isAuthenticated && (
        <LoginModal onSuccess={handleLoginSuccess} sessionExpired={authExpired} />
      )}
    </div>
  );
};
