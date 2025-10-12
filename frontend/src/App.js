import { useRef, useState } from "react";
import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import { Navigation } from "./components/Navigation/Navigation";
import { CrashPanel } from "./components/CrashPanel/CrashPanel";
import { MonitoringView } from "./views/MonitoringView";
import { Home } from "./pages/Home/Home.page";
import styles from "./App.module.css";

function App() {
  const [liveCrashes, setLiveCrashes] = useState([]);
  const [demoCrashes, setDemoCrashes] = useState([]);
  const pendingDemoCrashesRef = useRef(new Set());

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
    setDemoCrashes((prev) => {
      const existingIndex = prev.findIndex(crash => crash.key === crashData.key);

      if (existingIndex !== -1) {
        const updated = [...prev];
        updated[existingIndex] = {
          ...updated[existingIndex],
          ...crashData,
          logs: updated[existingIndex].logs,
        };
        return updated;
      }

      if (pendingDemoCrashesRef.current.has(crashData.key)) {
        return prev;
      }

      pendingDemoCrashesRef.current.add(crashData.key);

      setTimeout(() => {
        setDemoCrashes((current) => {
          if (current.some(crash => crash.key === crashData.key)) {
            pendingDemoCrashesRef.current.delete(crashData.key);
            return current;
          }

          const updatedCrashes = [crashData, ...current];

          setTimeout(() => {
            setDemoCrashes((inner) =>
              inner.map((crash) =>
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

          pendingDemoCrashesRef.current.delete(crashData.key);
          return updatedCrashes;
        });
      }, 3000);

      return prev;
    });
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
