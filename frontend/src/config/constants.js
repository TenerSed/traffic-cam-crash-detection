// Application Constants

export const APP_CONFIG = {
  name: "CrashWatch",
  version: "2.0.0",
  description: "AI-Powered Car Crash Detection System",
};

export const API_ENDPOINTS = {
  backend: {
    local: "http://localhost:5001",  // Updated to match new Flask backend
    production: "https://crashwatch-backend.onrender.com",
  },
  aiService: {
    local: "http://localhost:5053",
    production: "http://localhost:5053",
  },
};

export const WEBSOCKET_CONFIG = {
  reconnectInterval: 3000,
  maxReconnectAttempts: 5,
  pingInterval: 30000,
};

export const STREAM_TYPES = {
  LIVE: "live",
  DEMO: "demo",
};

export const EVENT_TYPES = {
  FRAME: "frame",
  CRASH_DETECTED: "crash_detected",
  CONNECTION_STATUS: "connection_status",
};

export const CRASH_SEVERITY = {
  LOW: "low",
  MEDIUM: "medium",
  HIGH: "high",
  CRITICAL: "critical",
};

export const UI_CONFIG = {
  fpsUpdateInterval: 1000,
  alertDuration: 3000,
  maxCrashHistory: 100,
};
