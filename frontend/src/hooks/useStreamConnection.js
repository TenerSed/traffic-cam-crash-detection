import { useEffect, useState, useRef } from "react";
import { wsService } from "../services/websocket.service";

export const useStreamConnection = (streamId, streamType, onCrashDetected) => {
  const [videoUrl, setVideoUrl] = useState(null);
  const [isConnected, setIsConnected] = useState(false);
  const [latestPrediction, setLatestPrediction] = useState(null);
  const [isAlerted, setIsAlerted] = useState(false);

  const handlersRegistered = useRef(false);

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
            console.log(`📹 Video URL for ${streamId}:`, data.url);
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
              console.log(`🚨 CRASH DETECTED on ${streamId}:`, data);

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
              console.log(`✅ Alert cleared for ${streamId}`);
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
