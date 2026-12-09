import type { ReactNode } from "react";
import AudioPlayground from "@/pages/AudioPlayground";
import TranscriptStudio from "@/pages/TranscriptStudio";
import SpeechAnalytics from "@/pages/SpeechAnalytics";
import { NotBuiltYet } from "@/components/NotBuiltYet";

export interface PageDef {
  path: string;
  title: string;
  element: ReactNode;
}

// Pages not yet implemented say which phase delivers them; they show no sample data.
export const PAGES: PageDef[] = [
  { path: "/audio", title: "Audio Playground", element: <AudioPlayground /> },
  { path: "/transcripts", title: "Transcript Studio", element: <TranscriptStudio /> },
  { path: "/analytics", title: "Speech Analytics", element: <SpeechAnalytics /> },
  { path: "/rag", title: "RAG Playground", element: <NotBuiltYet phase={5} /> },
  { path: "/voice", title: "Voice Assistant", element: <NotBuiltYet phase={6} /> },
  { path: "/inspector", title: "Pipeline Inspector", element: <NotBuiltYet phase={6} /> },
  { path: "/evaluation", title: "Model Evaluation", element: <NotBuiltYet phase={7} /> },
];
