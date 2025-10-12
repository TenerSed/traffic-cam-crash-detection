import { NavLink } from "react-router-dom";
import styles from "./Navigation.module.css";

export const Navigation = () => (
  <nav className={styles.navbar}>
    <NavLink
      to="/"
      className={({ isActive }) =>
        `${styles.navLink} ${isActive ? styles.activeLink : ""}`
      }
    >
      <h1 className={styles.brandName}>CrashWatch</h1>
    </NavLink>
    <div className={styles.linkGroup}>
      <NavLink
        to="/live"
        className={({ isActive }) =>
          `${styles.navLink} ${isActive ? styles.activeLink : ""}`
        }
      >
        Live
      </NavLink>
      <NavLink
        to="/demo"
        className={({ isActive }) =>
          `${styles.navLink} ${isActive ? styles.activeLink : ""}`
        }
      >
        Demo
      </NavLink>
    </div>
  </nav>
);
