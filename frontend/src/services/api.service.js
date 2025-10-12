import axios from "axios";
import { API_ENDPOINTS } from "../config/constants";

class APIService {
  constructor() {
    this.useLocal = true;
  }

  getBackendURL() {
    return this.useLocal
      ? API_ENDPOINTS.backend.local
      : API_ENDPOINTS.backend.production;
  }

  getAIServiceURL() {
    return this.useLocal
      ? API_ENDPOINTS.aiService.local
      : API_ENDPOINTS.aiService.production;
  }

  async fetchStreams(type) {
    try {
      // For live streams, use the new backend API endpoint
      if (type === "live") {
        const url = `${this.getBackendURL()}/api/cameras/live`;
        const response = await axios.get(url);
        // Transform backend response to match frontend expectations
        return {
          streams: response.data.cameras.map(cam => ({
            id: cam.id,
            location: cam.location || cam.id,
            url: cam.url,
          })),
        };
      }

      // For demo/other types, use original endpoint
      const url = `${this.getBackendURL()}/${type}`;
      const response = await axios.get(url);
      return response.data;
    } catch (error) {
      console.error(`Failed to fetch ${type} streams:`, error);
      throw error;
    }
  }

  async getStreamFrame(streamId) {
    try {
      const url = `${this.getBackendURL()}/stream/${streamId}/frame`;
      const response = await axios.get(url);
      return response.data;
    } catch (error) {
      console.error(`Failed to fetch frame for stream ${streamId}:`, error);
      throw error;
    }
  }

  async triggerEmergencyResponse(crashData, recipient) {
    try {
      const url = `${this.getAIServiceURL()}/emergency-call`;
      const response = await axios.post(url, {
        crashInfo: crashData,
        recipient: recipient,
      });
      return response.data;
    } catch (error) {
      console.error("Failed to trigger emergency response:", error);
      throw error;
    }
  }

  setEnvironment(useLocal) {
    this.useLocal = useLocal;
  }
}

export const apiService = new APIService();
