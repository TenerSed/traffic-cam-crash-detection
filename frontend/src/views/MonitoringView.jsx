import { useState, useEffect, useRef } from "react";
import { VideoFeed } from "../components/VideoFeed/VideoFeed";
import { apiService } from "../services/api.service";
import { formatCrashEvent } from "../utils/formatters";
import { UI_CONFIG } from "../config/constants";
import styles from "./MonitoringView.module.css";

export const MonitoringView = ({ streamType, onCrashEvent }) => {
  const [streams, setStreams] = useState([]);
  const [alertedCams, setAlertedCams] = useState({});
  const [selectedCamera, setSelectedCamera] = useState(null);
  const [viewMode, setViewMode] = useState("grid");
  const [currentPage, setCurrentPage] = useState(0);

  const previousCrashes = useRef([]);

  const isDemo = streamType === "demo";
  const CAMERAS_PER_PAGE = isDemo ? 1 : 2;

  useEffect(() => {
    const loadStreams = async () => {
      try {
        const data = await apiService.fetchStreams(streamType);
        if (data?.streams) {
          // Filter out cam6 and non-demo extras
          const filteredStreams = data.streams.filter(stream => stream.id !== "cam6");
          setStreams(filteredStreams);
        }
      } catch (error) {
        console.error("Failed to load streams:", error);
      }
    };

    loadStreams();
  }, [streamType]);

  useEffect(() => {
    const total = Math.max(1, Math.ceil(streams.length / CAMERAS_PER_PAGE));
    setCurrentPage((prev) => Math.min(prev, total - 1));
  }, [streams.length, CAMERAS_PER_PAGE]);

  const handleCrashDetection = (crashData) => {
    const formattedCrash = formatCrashEvent(crashData);
    onCrashEvent(formattedCrash);

    // Trigger alert animation
    setAlertedCams((prev) => ({ ...prev, [crashData.stream_id]: true }));

    setTimeout(() => {
      setAlertedCams((prev) => {
        const updated = { ...prev };
        delete updated[crashData.stream_id];
        return updated;
      });
    }, UI_CONFIG.alertDuration);
  };

  if (streams.length === 0) {
    return (
      <div className={styles.emptyView}>
        <div className={styles.loadingRing}></div>
        <h3>Initializing Stream Network...</h3>
        <p>Connecting to cameras</p>
      </div>
    );
  }

  if (viewMode === "focus" && selectedCamera) {
    return (
      <div className={styles.focusMode}>
        <div className={styles.focusHeader}>
          <button onClick={() => setViewMode("grid")} className={styles.backBtn}>
            ← BACK TO GRID
          </button>
          <h2>CAM-{selectedCamera.id} - {selectedCamera.location}</h2>
        </div>
        <div className={styles.focusVideoContainer}>
          <VideoFeed
            stream={selectedCamera}
            streamType={streamType}
            onCrashDetected={handleCrashDetection}
            onSelect={() => {}}
            isAlerted={false}
          />
        </div>
      </div>
    );
  }

  // Calculate pagination
  const totalPages = Math.max(1, Math.ceil(streams.length / CAMERAS_PER_PAGE));
  const startIndex = currentPage * CAMERAS_PER_PAGE;
  const endIndex = startIndex + CAMERAS_PER_PAGE;
  const visibleStreams = streams.slice(startIndex, endIndex);

  const goToNextPage = () => {
    setCurrentPage((prev) => Math.min(prev + 1, totalPages - 1));
  };

  const goToPrevPage = () => {
    setCurrentPage((prev) => Math.max(prev - 1, 0));
  };

  return (
    <div className={styles.monitoringView}>
      <div className={styles.controlBar}>
        <div className={styles.viewInfo}>
          <span className={styles.viewLabel}>
            {isDemo ? "DEMO PLAYBACK" : `${streamType.toUpperCase()} MONITORING`}
          </span>
          <span className={styles.cameraCount}>
            {isDemo
              ? `Demo ${Math.min(currentPage + 1, streams.length || 1)} of ${streams.length || 1}`
              : `Showing ${startIndex + 1}-${Math.min(endIndex, streams.length)} of ${streams.length} Cameras`}
          </span>
        </div>
      </div>

      <div
        className={`${styles.videoGrid} ${
          isDemo ? styles.singleColumn : ""
        }`}
      >
        {visibleStreams.map((stream) => (
          <VideoFeed
            key={stream.id}
            stream={stream}
            streamType={streamType}
            onCrashDetected={handleCrashDetection}
            onSelect={(cam) => {
              if (!isDemo) {
                setSelectedCamera(cam);
                setViewMode("focus");
              }
            }}
            isAlerted={alertedCams[stream.id]}
          />
        ))}
      </div>

      <div className={styles.bottomControls}>
        {totalPages > 1 && (
          <div className={`${styles.pagination} ${isDemo ? styles.demoPagination : ""}`}>
            <button
              onClick={goToPrevPage}
              className={styles.pageBtn}
              disabled={currentPage === 0}
            >
              {isDemo ? "← PREV DEMO" : "← PREV"}
            </button>
            <span className={styles.pageIndicator}>
              {isDemo
                ? `Clip ${currentPage + 1} / ${totalPages}`
                : `Page ${currentPage + 1} of ${totalPages}`}
            </span>
            <button
              onClick={goToNextPage}
              className={styles.pageBtn}
              disabled={currentPage === totalPages - 1}
            >
              {isDemo ? "NEXT DEMO →" : "NEXT →"}
            </button>
          </div>
        )}

        {isDemo && streams.length > 1 && (
          <div className={styles.demoDots}>
            {streams.map((_stream, index) => (
              <button
                key={_stream.id || index}
                className={`${styles.dot} ${index === currentPage ? styles.activeDot : ""}`}
                onClick={() => setCurrentPage(index)}
                aria-label={`Go to demo ${index + 1}`}
              />
            ))}
          </div>
        )}

        {streamType === "live" && (
          <div className={styles.disclaimer}>
            ⚠️ Using public Maryland traffic camera feeds. Detection accuracy may vary with video quality and conditions.
          </div>
        )}
      </div>
    </div>
  );
};
