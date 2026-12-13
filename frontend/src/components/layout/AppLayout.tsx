import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { CalendarDays, LogOut, TicketCheck } from "lucide-react";
import {
  Link,
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { useAuth } from "../../app/auth-context";

function PageTransition() {
  const location = useLocation();
  const reduceMotion = useReducedMotion();
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={location.pathname}
        initial={
          reduceMotion ? false : { opacity: 0, transform: "translateY(5px)" }
        }
        animate={{ opacity: 1, transform: "translateY(0px)" }}
        exit={
          reduceMotion
            ? { opacity: 0 }
            : { opacity: 0, transform: "translateY(-3px)" }
        }
        transition={
          reduceMotion
            ? { duration: 0 }
            : { duration: 0.19, ease: [0.23, 1, 0.32, 1] }
        }
      >
        <Outlet />
      </motion.div>
    </AnimatePresence>
  );
}

export function AppLayout() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const navItems = [
    { to: "/events", label: "Discover", icon: CalendarDays },
    { to: "/bookings", label: "My bookings", icon: TicketCheck },
    ...(user?.role === "admin"
      ? [{ to: "/admin", label: "Manage events", icon: CalendarDays }]
      : []),
  ];

  function logout() {
    signOut();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <header className="top-nav">
        <div className="wrap top-nav__inner">
          <Link
            className="brand"
            to="/events"
            aria-label="Incubyte Events home"
          >
            Incubyte<span>.</span>Events
          </Link>
          <nav className="desktop-nav" aria-label="Main navigation">
            {navItems.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/events"}
                className={({ isActive }) =>
                  `nav-link${isActive ? " is-active" : ""}`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="account-nav">
            <span className="account-nav__name">
              {user?.name}
              {user?.role === "admin" ? (
                <span className="account-nav__role"> · Admin</span>
              ) : null}
            </span>
            <button
              className="button button--secondary button--small"
              type="button"
              onClick={logout}
            >
              <LogOut size={15} aria-hidden="true" /> Sign out
            </button>
          </div>
        </div>
      </header>
      <main id="main-content" className="main-content">
        <PageTransition />
      </main>
      <nav className="mobile-nav" aria-label="Main navigation">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/events"}
            className={({ isActive }) =>
              `mobile-nav__link${isActive ? " is-active" : ""}`
            }
          >
            <Icon size={19} aria-hidden="true" />
            <span>{label}</span>
          </NavLink>
        ))}
        <button className="mobile-nav__link" type="button" onClick={logout}>
          <LogOut size={19} aria-hidden="true" />
          <span>Sign out</span>
        </button>
      </nav>
    </div>
  );
}
