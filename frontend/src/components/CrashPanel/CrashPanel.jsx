import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import axios from "axios";
import styles from "./CrashPanel.module.css";
import { formatLogTime } from "../../utils/formatters";
import { API_ENDPOINTS } from "../../config/constants";

const CrashItem = ({ crash, index, dispatchNumber, onCallDispatch }) => {
  const [isExpanded, setIsExpanded] = useState(index === 0);
  const [isCallingDispatch, setIsCallingDispatch] = useState(false);
  const [callStatus, setCallStatus] = useState(null);

  const handleCallDispatch = async () => {
    if (!dispatchNumber || dispatchNumber.length !== 10) {
      setCallStatus({ success: false, message: "Invalid dispatch number" });
      return;
    }

    setIsCallingDispatch(true);
    setCallStatus(null);

    try {
      const result = await onCallDispatch(crash, dispatchNumber);
      setCallStatus(result);
    } catch (error) {
      setCallStatus({ success: false, message: "Call failed" });
    } finally {
      setIsCallingDispatch(false);
    }
  };

  return (
    <motion.div
      className={styles.crashEntry}
      initial={{ opacity: 0, y: -20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ duration: 0.3, delay: index * 0.1 }}
    >
      <div className={styles.entryHeader} onClick={() => setIsExpanded(!isExpanded)}>
        <div className={styles.headerLeft}>
          <span className={styles.alertIcon}>⚠</span>
          <div>
            <div className={styles.entryTitle}>{crash.title}</div>
            <div className={styles.entryTime}>{crash.time}</div>
          </div>
        </div>
        <div className={styles.expandToggle}>
          {isExpanded ? "▼" : "▶"}
        </div>
      </div>

      {isExpanded && (
        <div className={styles.entryBody}>
          <div className={styles.infoRow}>
            <span className={styles.label}>Location:</span>
            <span className={styles.value}>{crash.location}</span>
          </div>

          <div className={styles.infoRow}>
            <span className={styles.label}>Details:</span>
            <span className={styles.value}>{crash.description}</span>
          </div>

          <div className={styles.activityLog}>
            <div className={styles.logHeader}>ACTIVITY LOG</div>
            {crash.logs.map((log, idx) => (
              <div key={idx} className={styles.logLine}>
                <span className={styles.logTime}>[{formatLogTime()}]</span>
                <span className={styles.logTag}>{log.source}</span>
                <span className={styles.logText}>{log.message}</span>
              </div>
            ))}
          </div>

          <div className={styles.callDispatchSection}>
            <button
              className={`${styles.callDispatchBtn} ${isCallingDispatch ? styles.calling : ""}`}
              onClick={handleCallDispatch}
              disabled={isCallingDispatch || !dispatchNumber || dispatchNumber.length !== 10}
            >
              {isCallingDispatch ? "📞 Calling..." : "📞 Call Dispatch"}
            </button>
            {callStatus && (
              <div className={`${styles.callStatus} ${callStatus.success ? styles.success : styles.error}`}>
                {callStatus.success ? "✓ Call initiated" : `✗ ${callStatus.message}`}
              </div>
            )}
          </div>
        </div>
      )}
    </motion.div>
  );
};

export const CrashPanel = ({
  crashes,
  mode = "demo",
  dispatchNumber = "",
  onDispatchNumberChange,
}) => {
  const [numberError, setNumberError] = useState("");

  const blockedNumbers = [
    "911", "999", "112", "000", // Emergency numbers
    "211", "311", "411", "511", "611", "711", "811", // Service numbers
  ];

  const handleNumberChange = (e) => {
    const value = e.target.value.replace(/[^0-9]/g, ""); // Only allow digits
    onDispatchNumberChange?.(value);

    // Check if it's a blocked number
    const normalizedValue = value.replace(/[\s\-\(\)]/g, "");
    const isBlocked = blockedNumbers.some(blocked =>
      normalizedValue.includes(blocked) || normalizedValue.startsWith(blocked)
    );

    if (isBlocked) {
      setNumberError("⚠️ Emergency/police numbers are not allowed");
    } else if (value.length !== 10 && value.length > 0) {
      setNumberError("⚠️ Must be exactly 10 digits");
    } else {
      setNumberError("");
    }
  };

  const getNormalizedLocation = (crash) => {
    const label = (crash.location || "").toLowerCase();
    if (label.includes("clip 1")) return "Alaskan Way and S Atlantic St";
    if (label.includes("clip 2")) return "Moore Street and Green Road";
    return crash.location;
  };

  const handleCallDispatch = async (crash, phoneNumber) => {
    const destination = `+1${phoneNumber}`;
    const payload = {
      destination,
      camera_id: crash.stream_id || crash.key || "demo",
      location: getNormalizedLocation(crash),
      confidence: crash.confidence || 95,
      timestamp: crash.timestamp || new Date().toISOString(),
    };

    try {
      const response = await axios.post(`${API_ENDPOINTS.backend.local}/voice/demo-call`, payload);
      return response.data;
    } catch (error) {
      console.error("Emergency call failed:", error);
      return {
        success: false,
        message: error.response?.data?.message || "Call failed",
      };
    }
  };

  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <div className={styles.headerTop}>
          <h2 className={styles.panelTitle}>DISPATCH INFO</h2>
          <div className={styles.counter}>{crashes.length}</div>
        </div>

        {mode === "live" ? (
          <div className={styles.disabledNotice}>
            <span className={styles.noticeIcon}>ℹ️</span>
            <span className={styles.noticeText}>Only available for demo</span>
          </div>
        ) : (
          <div className={styles.dispatchInput}>
            <label className={styles.inputLabel}>
              Dispatch Phone Number
            </label>
            <div className={styles.inputDescription}>
              Emergency number we will call regarding the accident
            </div>
            <input
              type="tel"
              className={`${styles.phoneInput} ${numberError ? styles.inputError : ""}`}
              placeholder="(555) 123-4567"
              value={dispatchNumber || ""}
              onChange={handleNumberChange}
              maxLength={10}
            />
            {numberError && (
              <div className={styles.errorMessage}>{numberError}</div>
            )}
          </div>
        )}
      </div>

      <div className={styles.scrollArea}>
        {mode === "live" ? (
          <div className={styles.emptyPanel}>
            <div className={styles.emptyIcon}>🚔</div>
            <div className={styles.emptyTitle}>Live Mode</div>
            <div className={styles.emptyText}>Dispatch is disabled for live feeds. Switch to Demo mode to test contacting features.</div>
          </div>
        ) : crashes.length === 0 ? (
          <div className={styles.emptyPanel}>
            <div className={styles.emptyIcon}>✓</div>
            <div className={styles.emptyTitle}>No Incidents</div>
            <div className={styles.emptyText}>All monitored areas are clear</div>
          </div>
        ) : (
          <AnimatePresence mode="popLayout">
            {crashes.map((crash, idx) => (
              <CrashItem
                key={`${crash.key}-${idx}`}
                crash={crash}
                index={idx}
                dispatchNumber={dispatchNumber}
                onCallDispatch={handleCallDispatch}
              />
            ))}
          </AnimatePresence>
        )}
      </div>
    </div>
  );
};
