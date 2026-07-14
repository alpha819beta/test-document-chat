export interface Source {
  index: number;
  document_id: string;
  filename: string;
  page: number | null;
  chunk_index: number;
  score: number;
  snippet: string;
}

export interface Usage {
  input_tokens: number;
  output_tokens: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  usage?: Usage | null;
  model?: string | null;
  error?: boolean;
  streaming?: boolean;
}

export interface DocumentSummary {
  document_id: string;
  filename: string;
  num_chunks: number;
  uploaded_at: string | null;
}

export interface Health {
  status: string;
  llm_model: string;
  embedding_model: string;
  qdrant: string;
  document_count: number | null;
  anthropic_configured: boolean;
}
