import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import styles from "./Home.module.css";

const CAPABILITIES = [
  {
    title: "Multi-Stream Processing",
    detail: "Process hundreds of video feeds simultaneously with distributed AI",
  },
  {
    title: "Collision Pattern Recognition",
    detail: "Identify T-bone, rear-end, head-on, and rollover crashes",
  },
  {
    title: "Emergency Dispatch Integration",
    detail: "Direct API connection to 911 systems with location data",
  },
];

const STATS = [
  { value: "24/7", label: "Monitoring" },
  { value: "<3s", label: "Detection Time" },
  { value: "99.8%", label: "Accuracy" },
];

export const Home = () => {
  const navigate = useNavigate();
  const [activeIndex, setActiveIndex] = useState(0);

  const stats = STATS;
  const capabilities = CAPABILITIES;

  useEffect(() => {
    const interval = setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % CAPABILITIES.length);
    }, 3000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className={styles.wrapper}>
      <div className={styles.leftPanel}>
        <div className={styles.logoSection}>
          <div className={styles.logoIcon}>
            <span className={styles.crashSymbol}>⚠</span>
          </div>
          <h1 className={styles.brandName}>CRASHWATCH</h1>
          <div className={styles.versionTag}>v2.0 NEURAL</div>
        </div>

        <div className={styles.statsGrid}>
          {stats.map((stat, idx) => (
            <div key={idx} className={styles.statBox}>
              <div className={styles.statValue}>{stat.value}</div>
              <div className={styles.statLabel}>{stat.label}</div>
            </div>
          ))}
        </div>

        <div className={styles.capabilityDisplay}>
          <div className={styles.capabilityLabel}>SYSTEM CAPABILITIES</div>
          {capabilities.map((cap, idx) => (
            <div
              key={idx}
              className={`${styles.capabilityItem} ${
                idx === activeIndex ? styles.capabilityActive : ""
              }`}
            >
              <div className={styles.capabilityTitle}>{cap.title}</div>
              <div className={styles.capabilityDetail}>{cap.detail}</div>
            </div>
          ))}
        </div>
      </div>

      <div className={styles.rightPanel}>
        <div className={styles.commandCenter}>
          <div className={styles.statusBar}>
            <span className={styles.statusDot}></span>
            <span>ALL SYSTEMS OPERATIONAL</span>
          </div>

          <h2 className={styles.missionTitle}>
            Intelligent Traffic Surveillance & Crash Response
          </h2>

          <p className={styles.missionDesc}>
            Deploy advanced computer vision models to analyze traffic patterns in
            real-time. Our neural networks detect vehicular collisions within
            milliseconds, automatically triggering emergency protocols and saving
            precious seconds when lives are at stake.
          </p>

          <div className={styles.actionGrid}>
            <button
              onClick={() => navigate("/live")}
              className={styles.actionCard}
            >
              <div className={styles.cardIcon}>📡</div>
              <div className={styles.cardTitle}>LIVE CAMERAS</div>
              <div className={styles.cardDesc}>
                Monitor active traffic camera feeds with real-time AI analysis
              </div>
              <div className={styles.cardArrow}>→</div>
            </button>

            <button
              onClick={() => navigate("/demo")}
              className={styles.actionCard}
            >
              <div className={styles.cardIcon}>🎬</div>
              <div className={styles.cardTitle}>DEMO FOOTAGE</div>
              <div className={styles.cardDesc}>
                Test detection algorithms on pre-recorded crash scenarios
              </div>
              <div className={styles.cardArrow}>→</div>
            </button>
          </div>

          <div className={styles.techStack}>
            <div className={styles.techLabel}>POWERED BY:</div>
            <div className={styles.techTags}>
              <span>PyTorch</span>
              <span>YOLO v8</span>
              <span>OpenCV</span>
              <span>WebRTC</span>
              <span>WebSocket</span>
            </div>
          </div>
        </div>
      </div>

      <div className={styles.backgroundGrid}></div>
    </div>
  );
};
