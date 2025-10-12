import { useEffect, useRef, useState } from "react";
import { wsService } from "../services/websocket.service";

const SOCKET_ENABLED_TYPES = new Set(["live", "demo"]);

export const useStreamConnection = (streamId, streamType, onCrashDetected, streamMeta = {}) => {
  const [videoUrl, setVideoUrl] = useState(null);
  const [isConnected, setIsConnected] = useState(false);
  const [latestPrediction, setLatestPrediction] = useState(null);
  const [isAlerted, setIsAlerted] = useState(false);

  const handlersRegistered = useRef(false);
  const streamLocation = streamMeta?.location;
  const shouldConnect = streamMeta?.shouldConnect ?? streamType === "live";

  useEffect(() => {
    if (!streamId || !SOCKET_ENABLED_TYPES.has(streamType)) {
      return;
    }

    if (!shouldConnect) {
      if (handlersRegistered.current) {
        wsService.leaveCamera(streamId);
        handlersRegistered.current = false;
      }
      if (streamType !== "live") {
        setVideoUrl(null);
      }
      setIsConnected(false);
      setLatestPrediction(null);
      setIsAlerted(false);
      return;
    }

    if (!wsService.isConnected()) {
      wsService.connect();
    }

    const connectTimer = setTimeout(() => {
      const currentlyConnected = wsService.isConnected();
      setIsConnected(currentlyConnected);

      if (!handlersRegistered.current) {
        handlersRegistered.current = true;

        wsService.joinCamera(streamId, {
          onVideoUrl: (data) => {
            if (streamType === "live") {
              console.log(`📹 Video URL for ${streamId}:`, data.url);
              setVideoUrl(data.url);
              setIsConnected(true);
            }
          },

          onPrediction: (data) => {
            const prediction = {
              label: data.label,
              confidence: data.confidence,
              text: data.prediction_text,
            };
            setLatestPrediction(prediction);
          },

          onAlert: (data) => {
            if (data.alert) {
              console.log(`🚨 CRASH DETECTED on ${streamId}:`, data);
              setIsAlerted(true);

              if (streamType === "demo" && typeof onCrashDetected === "function") {
                onCrashDetected({
                  stream_id: streamId,
                  timestamp: new Date().toISOString(),
                  location: streamLocation || streamId,
                  description: data.message || "Accident detected by AI model.",
                  confidence: data.confidence,
                  status: data.status,
                });
              }
            } else {
              console.log(`✅ Alert cleared for ${streamId}`);
              setIsAlerted(false);
            }
          },
        });

        if (streamType === "demo") {
          setIsConnected(true);
        }
      }
    }, 400);

    return () => {
      clearTimeout(connectTimer);
      if (handlersRegistered.current) {
        wsService.leaveCamera(streamId);
        handlersRegistered.current = false;
      }
      if (streamType !== "live") {
        setVideoUrl(null);
      }
      setLatestPrediction(null);
      setIsAlerted(false);
    };
  }, [streamId, streamType, onCrashDetected, streamLocation, shouldConnect]);

  return {
    videoUrl,
    isConnected,
    latestPrediction,
    isAlerted,
  };
};
