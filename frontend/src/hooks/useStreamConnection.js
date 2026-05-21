import { useEffect, useState, useRef } from "react";
import { wsService } from "../services/websocket.service";
import { apiService } from "../services/api.service";

export const useStreamConnection = (streamId, streamType, onCrashDetected, stream) => {
  const [videoUrl, setVideoUrl] = useState(null);
  const [isConnected, setIsConnected] = useState(false);
  const [latestPrediction, setLatestPrediction] = useState(null);
  const [isAlerted, setIsAlerted] = useState(false);

  const handlersRegistered = useRef(false);

  // ── Demo mode ────────────────────────────────────────────────────────────
  useEffect(() => {
    if (!streamId || streamType !== "demo") return;

    // Set video URL from the stream prop (served as a plain HTTP file)
    if (stream?.fileUrl || stream?.url) {
      setVideoUrl(stream.fileUrl || stream.url);
    }

    // Connect WebSocket so the backend can push crash alerts for demo cameras
    if (!wsService.isConnected()) {
      wsService.connect();
    }

    const connectAndJoin = () => {
      if (!handlersRegistered.current) {
        handlersRegistered.current = true;

        // Start backend processing for the demo video, then join the room
        apiService.startDemoStream(streamId).catch((err) => {
          console.error(`[demo] Failed to start demo stream ${streamId}:`, err);
        });

        wsService.joinCamera(streamId, {
          onPrediction: (data) => {
            setLatestPrediction({
              label: data.label,
              confidence: data.confidence,
              text: data.prediction_text,
            });
          },

          onAlert: (data) => {
            if (data.alert) {
              console.log(`[demo] CRASH DETECTED on ${streamId}:`, data);
              setIsAlerted(true);
              if (onCrashDetected) {
                onCrashDetected({
                  stream_id: streamId,
                  confidence: data.confidence,
                  message: data.message,
                  timestamp: Date.now(),
                  type: "crash_detected",
                });
              }
            } else {
              console.log(`[demo] Alert cleared for ${streamId}`);
              setIsAlerted(false);
            }
          },
        });

        setIsConnected(true);
      }
    };

    if (wsService.isConnected()) {
      connectAndJoin();
    } else {
      // The wsService re-joins on 'connect'; schedule the join once connected
      const pollInterval = setInterval(() => {
        if (wsService.isConnected()) {
          clearInterval(pollInterval);
          connectAndJoin();
        }
      }, 300);

      return () => {
        clearInterval(pollInterval);
        wsService.leaveCamera(streamId);
        handlersRegistered.current = false;
      };
    }

    return () => {
      wsService.leaveCamera(streamId);
      handlersRegistered.current = false;
    };
  }, [streamId, streamType, onCrashDetected, stream]);

  // ── Live mode ─────────────────────────────────────────────────────────────
  useEffect(() => {
    if (!streamId || streamType !== "live") return;

    // Connect to Socket.IO on first mount
    if (!wsService.isConnected()) {
      wsService.connect();
    }

    // Wait a bit for connection, then join camera
    const connectTimer = setTimeout(() => {
      setIsConnected(wsService.isConnected());

      if (!handlersRegistered.current) {
        handlersRegistered.current = true;

        // Join the camera with event handlers
        wsService.joinCamera(streamId, {
          onVideoUrl: (data) => {
            console.log(`[live] Video URL for ${streamId}:`, data.url);
            setVideoUrl(data.url);
          },

          onPrediction: (data) => {
            // Update latest prediction for display
            setLatestPrediction({
              label: data.label,
              confidence: data.confidence,
              text: data.prediction_text,
            });
          },

          onAlert: (data) => {
            if (data.alert) {
              // Accident detected!
              console.log(`[live] CRASH DETECTED on ${streamId}:`, data);

              setIsAlerted(true);

              // Call parent crash handler
              if (onCrashDetected) {
                onCrashDetected({
                  stream_id: streamId,
                  confidence: data.confidence,
                  message: data.message,
                  timestamp: Date.now(),
                  type: "crash_detected",
                });
              }
            } else {
              // Alert cleared
              console.log(`[live] Alert cleared for ${streamId}`);
              setIsAlerted(false);
            }
          },
        });
      }
    }, 500);

    // Cleanup on unmount
    return () => {
      clearTimeout(connectTimer);
      wsService.leaveCamera(streamId);
      handlersRegistered.current = false;
    };
  }, [streamId, streamType, onCrashDetected]);

  return {
    videoUrl,
    isConnected,
    latestPrediction,
    isAlerted,
  };
};
