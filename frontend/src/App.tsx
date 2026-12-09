import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "@/components/Layout";
import Login from "@/pages/Login";
import { PAGES } from "@/pages/registry";
import { useAuth } from "@/store/auth";

export default function App() {
  const token = useAuth((s) => s.token);
  if (!token) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        {PAGES.map((p) => (
          <Route key={p.path} path={p.path} element={p.element} />
        ))}
        <Route path="*" element={<Navigate to={PAGES[0].path} replace />} />
      </Route>
    </Routes>
  );
}
