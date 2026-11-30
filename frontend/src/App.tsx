import { Route, Routes } from "react-router-dom";
import AppLayout from "./layout/AppLayout";
import HomePage from "./pages/HomePage";
import TransformationPage from "./pages/TransformationPage";
import ReconciliationPage from "./pages/ReconciliationPage";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/transformation" element={<TransformationPage />} />
        <Route path="/reconciliation" element={<ReconciliationPage />} />
      </Route>
    </Routes>
  );
}
