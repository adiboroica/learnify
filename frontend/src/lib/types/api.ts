/** Content block types matching the backend API. */

export interface TextContent {
  type: "text";
  text: string;
}

export interface ImageContent {
  type: "image";
  image_url: string;
}

export type ContentBlock = TextContent | ImageContent;

export interface Section {
  level: number;
  title: string;
  content: ContentBlock[];
  children: Section[];
}

export interface DocumentMetadata {
  title: string | null;
  author: string | null;
}

export interface ExtractResponse {
  metadata: DocumentMetadata;
  sections: Section[];
}

export interface ResultSection {
  level: number;
  title: string;
  content: string;
  children: ResultSection[];
}

export interface ProgressUpdate {
  status:
    | "started"
    | "processing"
    | "chunking"
    | "reducing"
    | "complete"
    | "cancelled"
    | "error";
  message: string;
  current?: number;
  total?: number;
  /** Server-assigned id, present on the first event of a run so the client
   *  can wire reconnect/cancel. */
  job_id?: string;
  result?: string;
  /** Doc-title-rooted result tree. Present on `complete` and (with
   *  partial content) `cancelled`. The root carries the document title;
   *  the chapters live in its `children`. */
  result_section?: ResultSection;
}
