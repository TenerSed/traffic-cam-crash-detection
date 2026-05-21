import { useRef, useEffect } from "react";
import Hls from "hls.js";
import { useStreamConnection } from "../../hooks/useStreamConnection";
import styles from "./VideoFeed.module.css";

export const VideoFeed = ({ stream, streamType, onCrashDetected, onSelect, isAlerted }) => {
  const videoRef = useRef(null);
  const hlsRef = useRef(null);

  const { videoUrl, isConnected, latestPrediction, isAlerted: hookIsAlerted } = useStreamConnection(
    stream.id,
    streamType,
    onCrashDetected,
    stream
  );

  // Use the alerted status from the hook (real-time from backend)
  const alertStatus = isAlerted || hookIsAlerted;

  // Setup HLS video player when URL changes (live streams only)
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
        console.log(`HLS stream loaded for ${stream.id}`);
        video.play().catch(err => {
          console.error(`Failed to autoplay ${stream.id}:`, err);
        });
      });

      hls.on(Hls.Events.ERROR, (event, data) => {
        if (data.fatal) {
          console.error(`Fatal HLS error for ${stream.id}:`, data);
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

  const renderVideoArea = () => {
    if (streamType === "live" && videoUrl) {
      return (
        <video
          ref={videoRef}
          className={styles.videoFrame}
          autoPlay
          muted
          playsInline
        />
      );
    }

    if (streamType === "demo" && videoUrl) {
      return (
        <video
          ref={videoRef}
          className={styles.videoFrame}
          src={videoUrl}
          autoPlay
          muted
          playsInline
          loop
          onError={(e) => console.error(`Demo video error for ${stream.id}:`, e)}
        />
      );
    }

    return (
      <div className={styles.loadingState}>
        <div className={styles.loader}></div>
        <span>CONNECTING...</span>
      </div>
    );
  };

  return (
    <div
      className={`${styles.container} ${alertStatus ? styles.alerted : ""}`}
      onClick={() => onSelect(stream)}
    >
      <div className={styles.header}>
        <span className={styles.cameraId}>CAM-{stream.id}</span>
        <span className={`${styles.statusBadge} ${isConnected ? styles.online : styles.offline}`}>
          ● {isConnected ? "LIVE" : "OFFLINE"}
        </span>
      </div>

      <div className={styles.videoArea}>
        {renderVideoArea()}

        {/* Prediction overlay */}
        {latestPrediction && (
          <div className={styles.predictionOverlay}>
            <span className={styles.predictionLabel}>
              {latestPrediction.label}
            </span>
            <span className={styles.predictionConfidence}>
              {latestPrediction.confidence.toFixed(1)}%
            </span>
          </div>
        )}
      </div>

      <div className={styles.footer}>
        <div className={styles.locationTag}>📍 {stream.location}</div>
        {latestPrediction && (
          <div className={styles.statusText}>
            {latestPrediction.text || latestPrediction.label}
          </div>
        )}
      </div>
    </div>
  );
};
