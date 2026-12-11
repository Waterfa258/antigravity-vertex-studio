export type ProfileMode = "vertex_ai" | "ai_studio";
export type VertexAuthType = "adc" | "service_account";
export type ActiveTab = "playground" | "media" | "profiles" | "usage";
export type MediaKind = "image" | "video" | "music";

export interface MaskedProfile {
  id: string;
  label: string;
  mode: ProfileMode;
  project: string;
  location: string;
  auth_type: VertexAuthType;
  service_account_path: string;
  default_model: string;
  monthly_budget_usd: number;
  created_at: string;
  updated_at: string;
  is_active: boolean;
  has_api_key: boolean;
  api_key_masked: string;
  service_account_exists: boolean;
}

export interface SessionConfig {
  model: string;
  system_instruction: string;
  temperature: number;
  top_p: number;
  max_output_tokens: number;
  thinking_level: string;
  include_thoughts: boolean;
  json_mode: boolean;
  response_schema: string;
  google_search: boolean;
}

export interface AttachmentMeta {
  name: string;
  mime_type: string;
  size_bytes: number;
}

export interface PendingAttachment {
  name: string;
  mime_type: string;
  size_bytes: number;
  data_base64: string;
}

export interface UsageNumbers {
  input_tokens: number;
  output_tokens: number;
  thought_tokens: number;
  cached_tokens: number;
  total_tokens: number;
}

export interface GroundingSource {
  title: string;
  uri: string;
}

export interface ChatMessage {
  id?: string;
  role: "user" | "model";
  text: string;
  thought?: string;
  attachments?: AttachmentMeta[];
  grounding_sources?: GroundingSource[];
  model?: string;
  profile_id?: string;
  profile_label?: string;
  mode?: ProfileMode;
  usage?: UsageNumbers;
  cost_usd?: number;
  latency_ms?: number;
  cancelled?: boolean;
  timestamp?: string;
}

export interface ChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  config: SessionConfig;
  messages: ChatMessage[];
}

export interface SessionSummary {
  id: string;
  title: string;
  message_count: number;
  updated_at: string;
  model: string;
}

export interface ModelCatalogItem {
  id: string;
  label: string;
  group: string;
  description: string;
  context_window: number;
  max_output_tokens: number;
  input_usd_per_1m: number;
  output_usd_per_1m: number;
  cached_input_usd_per_1m: number;
  thinking_levels: string[];
  default_thinking_level: string;
  free_tier: boolean;
  pricing_note: string;
}

export interface VertexLocationPreset {
  id: string;
  label: string;
}

export interface UsageTotals {
  calls: number;
  playground_calls: number;
  media_calls: number;
  agent_calls: number;
  input_tokens: number;
  output_tokens: number;
  thought_tokens: number;
  cached_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
}

export interface ProfileUsageBreakdown {
  profile_id: string;
  profile_label: string;
  mode: ProfileMode;
  calls: number;
  total_tokens: number;
  estimated_cost_usd: number;
  monthly_budget_usd: number;
  budget_pct: number;
}

export interface ModelUsageBreakdown {
  model: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  thought_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
}

export interface UsageRecord {
  id: string;
  timestamp: string;
  profile_id: string;
  profile_label: string;
  mode: ProfileMode;
  model: string;
  source: "playground" | "media_studio" | "agent";
  input_tokens: number;
  output_tokens: number;
  thought_tokens: number;
  cached_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  latency_ms: number;
  ok: boolean;
  prompt_preview: string;
}

export interface UsageSummary {
  month: string;
  totals: UsageTotals;
  by_profile: ProfileUsageBreakdown[];
  by_model: ModelUsageBreakdown[];
  recent_records: UsageRecord[];
}

export interface EnvHints {
  adc_file_exists: boolean;
  adc_path_hint: string;
  env_project: string;
  env_location: string;
  has_env_gemini_key: boolean;
}

export interface TestResult {
  ok: boolean;
  mode: ProfileMode;
  project: string;
  location: string;
  auth_info: string;
  probe_model: string;
  sample_models: string[];
  latency_ms: number;
  error: string | null;
}

export interface MediaImageModel {
  id: string;
  label: string;
  backends: ProfileMode[];
  description: string;
  aspect_ratios: string[];
  sizes: string[];
  est_usd_by_size: Record<string, number>;
}

export interface MediaVideoModel {
  id: string;
  label: string;
  backends: ProfileMode[];
  description: string;
  aspect_ratios: string[];
  resolutions: string[];
  min_duration: number;
  max_duration: number;
  default_duration: number;
  supports_audio_toggle: boolean;
}

export interface MediaMusicModel {
  id: string;
  label: string;
  backends: ProfileMode[];
  description: string;
  est_usd_per_request: number;
}

export interface MediaCatalog {
  image: MediaImageModel[];
  video: MediaVideoModel[];
  music: MediaMusicModel[];
}

export interface MediaItem {
  id: string;
  kind: MediaKind;
  model: string;
  mode: ProfileMode;
  profile_id: string;
  profile_label: string;
  prompt: string;
  file_path: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  aspect_ratio: string;
  resolution: string;
  duration_sec: number;
  interaction_id: string;
  lyrics: string;
  cost_usd: number;
  created_at: string;
  file_exists?: boolean;
}

export interface MediaJobView {
  job_id: string;
  kind: MediaKind;
  profile_id: string;
  profile_label: string;
  mode: ProfileMode;
  model: string;
  status: "running" | "done" | "error" | "cancelled";
  stage: string;
  finished: boolean;
  items: MediaItem[];
  text: string;
  cost_usd: number;
  latency_ms: number;
  error: string | null;
  snapshot?: Snapshot;
}

export interface MediaChunkResponse {
  media_id: string;
  mime_type: string;
  total_bytes: number;
  offset: number;
  next_offset: number;
  done: boolean;
  chunk_base64: string;
}

export interface Snapshot {
  active_profile_id: string | null;
  active_profile: MaskedProfile | null;
  profiles: MaskedProfile[];
  active_session_id: string;
  active_session: ChatSession;
  sessions: SessionSummary[];
  usage: UsageSummary;
  media_output_dir: string;
  media_items: MediaItem[];
  catalog: {
    default_model: string;
    models: ModelCatalogItem[];
    vertex_locations: VertexLocationPreset[];
    media: MediaCatalog;
  };
  env_hints: EnvHints;
  notice?: string | null;
  last_test?: TestResult | null;
}

export interface StreamJobView {
  job_id: string;
  session_id: string;
  profile_id: string;
  profile_label: string;
  mode: ProfileMode;
  model: string;
  status: "running" | "done" | "error" | "cancelled";
  finished: boolean;
  text: string;
  thought: string;
  grounding_sources: GroundingSource[];
  usage: UsageNumbers;
  cost_usd: number;
  latency_ms: number;
  error: string | null;
  snapshot?: Snapshot;
}

export interface ProfileFormDraft {
  id: string;
  label: string;
  mode: ProfileMode;
  project: string;
  location: string;
  customLocation: string;
  auth_type: VertexAuthType;
  service_account_path: string;
  api_key: string;
  default_model: string;
  monthly_budget_usd: string;
  set_active: boolean;
}
