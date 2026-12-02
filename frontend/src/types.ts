export interface Doc {
  _id: string;
  filename: string;
  status: "processing" | "ready" | "failed";
  chunks: number;
  size: number;
  error?: string;
}

export interface ConvSummary {
  _id: string;
  title: string;
  updated_at: string;
}

export interface Citation {
  n: number;
  filename: string;
  page: number;
  text: string;
}

export interface Message {
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
}