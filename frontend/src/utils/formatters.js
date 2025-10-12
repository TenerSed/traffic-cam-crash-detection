// Time formatting utilities
export const formatTimestamp = (timestamp) => {
  return new Date(timestamp)
    .toLocaleTimeString("en-US", {
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    })
    .toLowerCase()
    .replace(/\s/g, "");
};

export const formatLogTime = () => {
  return new Date().toLocaleTimeString("en-US", { hour12: false });
};

// Crash data formatting
export const formatCrashEvent = (payload) => {
  return {
    id: payload.stream_id,
    title: `Crash on CAM-${payload.stream_id}`,
    time: formatTimestamp(payload.timestamp),
    location: payload.location,
    description: payload.description,
    severity: payload.severity || "medium",
    key: payload.stream_id,
    timestamp: payload.timestamp,
    logs: [
      {
        type: "alert",
        source: "AI",
        message: "Crash pattern detected",
        timestamp: Date.now(),
      },
      {
        type: "action",
        source: "SYS",
        message: "Analyzing severity...",
        timestamp: Date.now() + 100,
      },
      {
        type: "action",
        source: "911",
        message: "Emergency dispatch initiated",
        timestamp: Date.now() + 200,
      },
    ],
  };
};

// Stream utilities
export const generateStreamKey = (type, id) => {
  return `${type}-${id}`;
};

export const parseStreamKey = (key) => {
  const [type, id] = key.split("-");
  return { type, id };
};
