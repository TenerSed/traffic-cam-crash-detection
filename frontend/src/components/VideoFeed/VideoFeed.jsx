import { useEffect, useRef, useState } from "react";
import Hls from "hls.js";
import { useStreamConnection } from "../../hooks/useStreamConnection";
import { apiService } from "../../services/api.service";
import styles from "./VideoFeed.module.css";

export const VideoFeed = ({ stream, streamType, onCrashDetected, onSelect, isAlerted }) => {
  const videoRef = useRef(null);
  const hlsRef = useRef(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [hasStartedProcessing, setHasStartedProcessing] = useState(false);
  const [isStartingDemo, setIsStartingDemo] = useState(false);
  const [startError, setStartError] = useState(null);

  const isDemo = streamType === "demo";
  const demoSource = isDemo ? stream.fileUrl || stream.url : null;

  const { videoUrl, isConnected, latestPrediction, isAlerted: hookIsAlerted } = useStreamConnection(
    stream.id,
    streamType,
    onCrashDetected,
    {
      location: stream.location,
      shouldConnect: !isDemo || hasStartedProcessing,
    }
  );

  const livePrediction = latestPrediction
    ? {
        ...latestPrediction,
        label: "No Accident",
        text: "No accidents detected",
      }
    : isConnected
      ? {
          label: "No Accident",
          confidence: 100,
          text: "No accidents detected",
        }
      : null;
  const displayPrediction = streamType === "live" ? livePrediction : latestPrediction;

  // Use the alerted status from the hook (real-time from backend)
  const alertStatus = streamType === "live" ? false : (isAlerted || hookIsAlerted);
  const statusClass = isDemo
    ? hasStartedProcessing
      ? styles.demoActive
      : styles.demo
    : isConnected
      ? styles.online
      : styles.offline;
  const statusLabel = isDemo
    ? hasStartedProcessing
      ? "ANALYZING"
      : "READY"
    : isConnected
      ? "LIVE"
      : "OFFLINE";

  useEffect(() => {
    setIsPlaying(false);
    setHasStartedProcessing(false);
    setIsStartingDemo(false);
    setStartError(null);
  }, [stream.id]);

  useEffect(() => {
    if (!isDemo || !videoRef.current) {
      return;
    }

    const video = videoRef.current;

    if (demoSource && video.src !== demoSource) {
      video.src = demoSource;
      video.load();
    }

    const handlePlay = () => setIsPlaying(true);
    const handlePause = () => setIsPlaying(false);
    const handleEnded = () => setIsPlaying(false);

    video.addEventListener("play", handlePlay);
    video.addEventListener("pause", handlePause);
    video.addEventListener("ended", handleEnded);
    setIsPlaying(false);

    return () => {
      video.removeEventListener("play", handlePlay);
      video.removeEventListener("pause", handlePause);
      video.removeEventListener("ended", handleEnded);
    };
  }, [isDemo, demoSource, stream.id]);

  // Setup HLS video player when URL changes
  useEffect(() => {
    if (!videoUrl || !videoRef.current || streamType !== "live") {
      return;
    }

    const video = videoRef.current;

    // Clean up previous HLS instance
    if (hlsRef.current) {
      hlsRef.current.destroy();
      hlsRef.current = null;
    }

    if (Hls.isSupported()) {
      // Use HLS.js for browsers that don't have native HLS support
      const hls = new Hls({
        enableWorker: true,
        lowLatencyMode: true,
        backBufferLength: 90,
      });

      hls.loadSource(videoUrl);
      hls.attachMedia(video);

      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        console.log(`✅ HLS stream loaded for ${stream.id}`);
        video.play().catch(err => {
          console.error(`Failed to autoplay ${stream.id}:`, err);
        });
      });

      hls.on(Hls.Events.ERROR, (_event, data) => {
        if (data.fatal) {
          console.error(`❌ Fatal HLS error for ${stream.id}:`, data);
          switch (data.type) {
            case Hls.ErrorTypes.NETWORK_ERROR:
              console.log("Network error, trying to recover...");
              hls.startLoad();
              break;
            case Hls.ErrorTypes.MEDIA_ERROR:
              console.log("Media error, trying to recover...");
              hls.recoverMediaError();
              break;
            default:
              console.log("Unrecoverable error, destroying HLS instance");
              hls.destroy();
              break;
          }
        }
      });

      hlsRef.current = hls;
    } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
      // Native HLS support (Safari)
      video.src = videoUrl;
      video.addEventListener('loadedmetadata', () => {
        video.play().catch(err => {
          console.error(`Failed to play video for ${stream.id}:`, err);
        });
      });
    }

    // Cleanup on unmount
    return () => {
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
    };
  }, [videoUrl, stream.id, streamType]);

  const handleDemoPlay = async (event) => {
    if (!isDemo || !videoRef.current) {
      return;
    }

    event.stopPropagation();

    setStartError(null);

    try {
      if (!hasStartedProcessing && !isStartingDemo) {
        setIsStartingDemo(true);
        await apiService.startDemoStream(stream.id);
        setHasStartedProcessing(true);
      }
    } catch (error) {
      console.error(`Failed to start demo processing for ${stream.id}:`, error);
      setStartError("Failed to start AI analysis. Please try again.");
      setIsStartingDemo(false);
      return;
    }

    setIsStartingDemo(false);

    const playPromise = videoRef.current.play();
    if (playPromise?.catch) {
      playPromise.catch((err) => {
        console.error(`Failed to play demo ${stream.id}:`, err);
      });
    }
  };

  return (
    <div
      className={`${styles.container} ${isDemo ? styles.demoContainer : ""} ${
        alertStatus ? styles.alerted : ""
      }`}
      onClick={() => {
        if (!isDemo) {
          onSelect(stream);
        }
      }}
    >
      <div className={styles.header}>
        <span className={styles.cameraId}>CAM-{stream.id}</span>
        <span className={`${styles.statusBadge} ${statusClass}`}>
          ● {statusLabel}
        </span>
      </div>

      <div className={styles.videoArea}>
        {isDemo ? (
          demoSource ? (
            <>
              <video
                ref={videoRef}
                className={styles.videoFrame}
                playsInline
                controls
                preload="metadata"
              />
              {!isPlaying && (
                <button
                  type="button"
                  className={styles.playOverlay}
                  onClick={handleDemoPlay}
                  disabled={isStartingDemo}
                >
                  <span className={styles.playIcon}>
                    {isStartingDemo ? "…" : "▶"}
                  </span>
                  <span className={styles.playLabel}>
                    {isStartingDemo ? "Starting..." : "Play Demo"}
                  </span>
                </button>
              )}
              {startError && (
                <div className={styles.demoError}>{startError}</div>
              )}
            </>
          ) : (
            <div className={styles.loadingState}>
              <div className={styles.loader}></div>
              <span>DEMO FOOTAGE UNAVAILABLE</span>
            </div>
          )
        ) : streamType === "live" && videoUrl ? (
          <video
            ref={videoRef}
            className={styles.videoFrame}
            autoPlay
            muted
            playsInline
          />
        ) : (
          <div className={styles.loadingState}>
            <div className={styles.loader}></div>
            <span>CONNECTING...</span>
          </div>
        )}

        {/* Prediction overlay */}
        {displayPrediction && (
          <div className={styles.predictionOverlay}>
            <span className={styles.predictionLabel}>
              {displayPrediction.label}
            </span>
            <span className={styles.predictionConfidence}>
              {(displayPrediction.confidence).toFixed(1)}%
            </span>
          </div>
        )}
      </div>

      <div className={styles.footer}>
        <div className={styles.locationTag}>📍 {stream.location}</div>
        {displayPrediction && (
          <div className={styles.statusText}>
            {displayPrediction.text || displayPrediction.label}
          </div>
        )}
      </div>
    </div>
  );
};
