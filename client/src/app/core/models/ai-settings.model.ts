export type AiProvider = 'deepseek' | 'claude' | 'manual';

export const AI_PROVIDERS: AiProvider[] = ['deepseek', 'claude', 'manual'];

export const AI_PROVIDER_LABELS: Record<AiProvider, string> = {
  deepseek: 'DeepSeek',
  claude: 'Claude',
  manual: 'Copier / coller manuellement',
};




/** Moteurs IA utilisables en mode copier / coller (doit rester aligné sur le serveur). */
export type ManualAiProvider = 'deepseek' | 'claude';

export interface ManualAiProviderOption {
  value: ManualAiProvider;
  label: string;
  url: string;
}

export const MANUAL_AI_PROVIDERS: ManualAiProviderOption[] = [
  { value: 'deepseek', label: 'DeepSeek', url: 'https://chat.deepseek.com/' },
  { value: 'claude', label: 'Claude', url: 'https://claude.ai/new' },
];

/** URL d'ouverture du moteur, indexée par fournisseur. */
export const MANUAL_AI_PROVIDER_URLS: Record<ManualAiProvider, string> =
  MANUAL_AI_PROVIDERS.reduce(
    (acc, option) => ({ ...acc, [option.value]: option.url }),
    {} as Record<ManualAiProvider, string>,
  );

export interface AiSettings {
  ai_provider: AiProvider;
  provider_label: string;
  deepseek_api_key: string;
  deepseek_model: string;
  anthropic_api_key: string;
  anthropic_model: string;
  manual_ai_provider: ManualAiProvider;
  manual_provider_label: string;
  manual_model: string;
}

export interface AiSettingsUpdate {
  ai_provider?: AiProvider;
  deepseek_api_key?: string;
  deepseek_model?: string;
  anthropic_api_key?: string;
  anthropic_model?: string;
  manual_ai_provider?: ManualAiProvider;
}
