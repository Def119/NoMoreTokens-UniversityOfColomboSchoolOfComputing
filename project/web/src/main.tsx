import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Buyer, Worker } from "./MarketViews";
import { read, key, type Market } from "./market";
import SampleOrder from "./SampleOrder";
import "./style.css";

function App() {
  const [route, navigate] = useState(location.hash.slice(1) || "browse");
  const [market, setMarket] = useState(read);
  useEffect(() => {
    const change = () => {
      navigate(location.hash.slice(1) || "browse");
      window.scrollTo(0, 0);
    };
    const sync = (e: StorageEvent) => {
      if (e.key === key) setMarket(read());
    };
    window.addEventListener("hashchange", change);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("hashchange", change);
      window.removeEventListener("storage", sync);
    };
  }, []);
  const save = (next: Market) => {
    localStorage.setItem(key, JSON.stringify(next));
    setMarket(next);
  };
  return (
    <>
      <header>
        <a href="#browse">MakeWise</a>
        <nav aria-label="Workspace">
          <a href="#browse">Browse makers</a>
          <a href="#sent">My enquiries</a>
          <a href="#worker/profile">Workshop workspace</a>
        </nav>
      </header>
      <main>
        <p className="label">
          Local preview · Sample workshops · Saved in this browser
        </p>
        {route === "sample" ? (
          <SampleOrder />
        ) : route.startsWith("worker/") ? (
          <Worker market={market} save={save} tab={route.split("/")[1]} />
        ) : (
          <Buyer market={market} save={save} route={route} />
        )}
        <footer>
          <a href="#sample">Example production assessment</a>
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
