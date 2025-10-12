import { io } from "socket.io-client";
import { API_ENDPOINTS } from "../config/constants";

class WebSocketService {
  constructor() {
    this.socket = null;
    this.cameraHandlers = new Map(); // Store handlers per camera
    this.joinedCameras = new Set(); // Track which cameras we've joined
    this.useLocalEnvironment = true;
    this.isConnecting = false;
  }

  getBaseURL() {
    return this.useLocalEnvironment
      ? API_ENDPOINTS.backend.local
      : API_ENDPOINTS.backend.production;
  }

  connect() {
    if (this.socket) {
      console.log(
        "🔍 Socket state",
        "connected:", this.socket.connected,
        "disconnected:", this.socket.disconnected,
        "isConnecting:", this.isConnecting
      );

      if (this.socket.connected) {
        console.log("✅ Socket already connected");
        return;
      }

      if (this.isConnecting) {
        console.log("⏳ Socket connection already in progress");
        return;
      }

      if (this.socket.disconnected) {
        console.log("🔄 Reconnecting existing Socket.IO instance");
        this.isConnecting = true;
        this.socket.connect();
      }

      return;
    }

    const url = this.getBaseURL();
    console.log(`🔌 Connecting to Socket.IO server: ${url}`);

    this.socket = io(url, {
      transports: ["websocket", "polling"],
      reconnection: true,
      reconnectionAttempts: 5,
      reconnectionDelay: 3000,
      autoConnect: false,
    });

    this.setupGlobalHandlers();
    this.isConnecting = true;
    this.socket.connect();
  }

  setupGlobalHandlers() {
    this.socket.on("connect", () => {
      console.log("✅ Socket.IO connected!");
      this.isConnecting = false;

      // Rejoin all previously joined cameras
      this.joinedCameras.forEach((cameraId) => {
        this.joinCamera(cameraId);
      });
    });

    this.socket.on("connect_error", (error) => {
      console.error("❌ Socket.IO connection error:", error?.message ?? error);
      this.isConnecting = false;
    });

    this.socket.on("disconnect", () => {
      console.log("❌ Socket.IO disconnected");
      this.isConnecting = false;
    });

    this.socket.on("connection_response", (data) => {
      console.log("🔌 Connection response:", data);
    });

    this.socket.on("error", (data) => {
      console.error("❌ Socket error:", data);
    });

    // Listen for predictions from all cameras
    this.socket.on("prediction", (data) => {
      const cameraId = data.camera_id;
      const handlers = this.cameraHandlers.get(cameraId);

      if (handlers?.onPrediction) {
        handlers.onPrediction(data);
      }
    });

    // Listen for alerts from all cameras
    this.socket.on("alert", (data) => {
      const cameraId = data.camera_id;
      const handlers = this.cameraHandlers.get(cameraId);

      if (handlers?.onAlert) {
        handlers.onAlert(data);
      }
    });

    // Listen for video URLs
    this.socket.on("video_url", (data) => {
      const cameraId = data.camera_id;
      const handlers = this.cameraHandlers.get(cameraId);

      if (handlers?.onVideoUrl) {
        handlers.onVideoUrl(data);
      }
    });

    this.socket.on("join_success", (data) => {
      console.log(`✅ Successfully joined camera: ${data.camera_id}`);
    });

    this.socket.on("leave_success", (data) => {
      console.log(`👋 Successfully left camera: ${data.camera_id}`);
    });
  }

  /**
   * Join a camera to start receiving predictions and alerts
   * @param {string} cameraId - Camera ID (e.g., 'cam1')
   * @param {object} handlers - Event handlers { onPrediction, onAlert, onVideoUrl }
   */
  joinCamera(cameraId, handlers = {}) {
    // Store handlers for this camera first
    if (Object.keys(handlers).length > 0) {
      this.cameraHandlers.set(cameraId, handlers);
    }

    // Mark as intended to join
    this.joinedCameras.add(cameraId);

    if (!this.socket?.connected) {
      console.warn("Socket not connected. Will join when connected.");
      if (!this.socket) {
        this.connect();
      }
      return;
    }

    console.log(`📡 Joining camera: ${cameraId}`);

    // Send join event to backend
    this.socket.emit("join_camera", { camera_id: cameraId });
  }

  /**
   * Leave a camera to stop receiving updates
   * @param {string} cameraId - Camera ID
   */
  leaveCamera(cameraId) {
    if (!this.socket?.connected) return;

    console.log(`👋 Leaving camera: ${cameraId}`);

    this.socket.emit("leave_camera", { camera_id: cameraId });
    this.cameraHandlers.delete(cameraId);
    this.joinedCameras.delete(cameraId);
  }

  /**
   * Disconnect from the Socket.IO server
   */
  disconnect() {
    if (this.socket) {
      console.log("🔌 Disconnecting from Socket.IO server");
      this.socket.disconnect();
      this.socket = null;
      this.cameraHandlers.clear();
      this.joinedCameras.clear();
      this.isConnecting = false;
    }
  }

  /**
   * Check if socket is connected
   */
  isConnected() {
    return this.socket?.connected || false;
  }

  /**
   * Get available cameras list
   */
  getAvailableCameras(callback) {
    if (!this.socket?.connected) {
      console.warn("Socket not connected");
      return;
    }

    this.socket.once("available_cameras", callback);
    this.socket.emit("get_available_cameras", {});
  }
}


let wsServiceSingleton;

if (typeof window !== "undefined") {
  if (window.__CRASHWATCH_WS_SERVICE__) {
    wsServiceSingleton = window.__CRASHWATCH_WS_SERVICE__;
  } else {
    wsServiceSingleton = new WebSocketService();
    window.__CRASHWATCH_WS_SERVICE__ = wsServiceSingleton;
  }
} else {
  wsServiceSingleton = new WebSocketService();
}

export const wsService = wsServiceSingleton;
