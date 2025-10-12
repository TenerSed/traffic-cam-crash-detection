import { useState } from "react";
import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import { Navigation } from "./components/Navigation/Navigation";
import { CrashPanel } from "./components/CrashPanel/CrashPanel";
import { MonitoringView } from "./views/MonitoringView";
import { Home } from "./pages/Home/Home.page";
import styles from "./App.module.css";

function App() {
  const [liveCrashes, setLiveCrashes] = useState([]);
  const [demoCrashes, setDemoCrashes] = useState([]);

  const handleLiveCrash = (crashData) => {
    setLiveCrashes((prev) => [crashData, ...prev]);

    // Auto-update logs after delay
    setTimeout(() => {
      setLiveCrashes((prevCrashes) =>
        prevCrashes.map((crash) =>
          crash.key === crashData.key
            ? {
                ...crash,
                logs: [
                  ...crash.logs,
                  {
                    type: "output",
                    source: "action",
                    message: "Call completed, help on the way",
                  },
                ],
              }
            : crash
        )
      );
    }, 20000);
  };

  const handleDemoCrash = (crashData) => {
    setDemoCrashes((prev) => [crashData, ...prev]);

    setTimeout(() => {
      setDemoCrashes((prevCrashes) =>
        prevCrashes.map((crash) =>
          crash.key === crashData.key
            ? {
                ...crash,
                logs: [
                  ...crash.logs,
                  {
                    type: "output",
                    source: "action",
                    message: "Call completed, help on the way",
                  },
                ],
              }
            : crash
        )
      );
    }, 20000);
  };

  return (
    <Router>
      <Navigation />
      <div className={styles.appContainer}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route
            path="/live"
            element={
              <>
                <MonitoringView streamType="live" onCrashEvent={handleLiveCrash} />
                <CrashPanel crashes={liveCrashes} mode="live" />
              </>
            }
          />
          <Route
            path="/demo"
            element={
              <>
                <MonitoringView streamType="demo" onCrashEvent={handleDemoCrash} />
                <CrashPanel crashes={demoCrashes} mode="demo" />
              </>
            }
          />
        </Routes>
      </div>
    </Router>
  );
}

export default App;
