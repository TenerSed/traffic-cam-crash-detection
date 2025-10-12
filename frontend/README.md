# Frontend

This frontend is a React application that provides a user interface for monitoring video streams and viewing accident detection alerts from the backend.

## Features

- **Real-time Monitoring:** Displays live and pre-recorded video streams with real-time accident detection overlays.
- **WebSocket Integration:** Connects to the backend via WebSockets to receive instant crash alerts and other events.
- **Dynamic UI:** Features a responsive and interactive interface for viewing camera feeds, crash details, and system status.
- **Live and Demo Modes:** Supports both live camera monitoring and playback of pre-recorded demo scenarios.
- **Emergency Dispatch Simulation:** In demo mode, allows users to trigger a simulated emergency call to a specified phone number.

## Getting Started

### Prerequisites

- Node.js (v14+)
- `npm` or `yarn` for package management

### Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/your-repo-name.git
    cd your-repo-name/frontend
    ```

2.  **Install dependencies:**
    ```bash
    npm install
    ```

### Running the Application

To start the frontend development server, run:
```bash
npm start
```
The application will be accessible at `http://localhost:3000`.

## File Descriptions

- **`public/index.html`**: The main HTML file that serves as the entry point for the React application.
- **`src/index.js`**: The top-level JavaScript file that renders the `App` component into the DOM.
- **`src/App.js`**: The main application component that sets up routing and manages the overall layout and state.
- **`src/pages/Home/Home.page.js`**: The landing page of the application, providing an overview of the system and navigation to other sections.
- **`src/views/MonitoringView.jsx`**: A view component that displays a grid of video feeds for either live or demo streams.
- **`src/components/VideoFeed/VideoFeed.jsx`**: A component that renders an individual video stream and handles crash detection alerts.
- **`src/components/CrashPanel/CrashPanel.jsx`**: A panel that displays a log of detected crash events.
- **`src/services/api.service.js`**: A service that handles all communication with the backend REST API.
- **`src/services/websocket.service.js`**: A service that manages the WebSocket connection to the backend for real-time updates.
- **`src/config/constants.js`**: Contains configuration constants for the frontend, such as API endpoints.
