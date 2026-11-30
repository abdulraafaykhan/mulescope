/**
 * Root: providers (TanStack Query, account drawer) and routes. The Evals,
 * Evaluation and Observability pages and the case workspace (which carries
 * React Flow) are lazy-loaded.
 */
import { lazy, Suspense } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, RouterProvider } from "react-router";
import { Layout } from "./Layout";
import { AccountDrawerProvider } from "./AccountDrawerContext";
import { QueuePage } from "../features/queue/QueuePage";
import { SkeletonRows } from "../components/ui/primitives";

const CaseWorkspace = lazy(() => import("../features/case-workspace/CaseWorkspace"));
const EvalsPage = lazy(() => import("../features/evals/EvalsPage"));
const EvaluationLayout = lazy(() => import("../features/evaluation/EvaluationLayout"));
const ObservabilityPage = lazy(() => import("../features/observability/ObservabilityPage"));

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 5_000, refetchOnWindowFocus: false, retry: 1 } },
});

const fallback = <SkeletonRows rows={8} />;

const router = createBrowserRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <QueuePage /> },
      { path: "cases/:caseId", element: <Suspense fallback={fallback}><CaseWorkspace /></Suspense> },
      { path: "evals", element: <Suspense fallback={fallback}><EvalsPage /></Suspense> },
      { path: "evaluation/:section?", element: <Suspense fallback={fallback}><EvaluationLayout /></Suspense> },
      { path: "observability", element: <Suspense fallback={fallback}><ObservabilityPage /></Suspense> },
    ],
  },
]);

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AccountDrawerProvider>
        <RouterProvider router={router} />
      </AccountDrawerProvider>
    </QueryClientProvider>
  );
}
