export type AiProvider = 'deepseek' | 'claude' | 'manual';

export const AI_PROVIDERS: AiProvider[] = ['deepseek', 'claude', 'manual'];

export const AI_PROVIDER_LABELS: Record<AiProvider, string> = {
  deepseek: 'DeepSeek',
  claude: 'Claude',
  manual: 'Copier / coller manuellement',
};

export interface AiSettings {
  ai_provider: AiProvider;
  provider_label: string;
  deepseek_api_key: string;
  deepseek_model: string;
  anthropic_api_key: string;
  anthropic_model: string;
}

export interface AiSettingsUpdate {
  ai_provider?: AiProvider;
  deepseek_api_key?: string;
  deepseek_model?: string;
  anthropic_api_key?: string;
  anthropic_model?: string;
}
