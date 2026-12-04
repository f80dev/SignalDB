export type AiProvider = 'deepseek' | 'claude' | 'manual';

export const AI_PROVIDERS: AiProvider[] = ['deepseek', 'claude', 'manual'];

export const AI_PROVIDER_LABELS: Record<AiProvider, string> = {
  deepseek: 'DeepSeek',
  claude: 'Claude',
  manual: 'Copier / coller manuellement',
};

/** Moteurs IA utilisables en mode copier / coller (doit rester aligné sur le serveur). */
export type ManualAiProvider = 'deepseek' | 'claude' | 'gemini';

export interface ManualAiProviderOption {
  value: ManualAiProvider;
  label: string;
  url: string;
}

export const MANUAL_AI_PROVIDERS: ManualAiProviderOption[] = [
  { value: 'deepseek', label: 'DeepSeek', url: 'https://chat.deepseek.com/' },
  { value: 'claude', label: 'Claude', url: 'https://claude.ai/new' },
  { value: 'gemini', label: 'Gemini', url: 'https://gemini.google.com/app' }
];

/** URL d'ouverture du moteur, indexée par fournisseur. */
export const MANUAL_AI_PROVIDER_URLS = Object.fromEntries(
  MANUAL_AI_PROVIDERS.map((option) => [option.value, option.url]),
) as Record<ManualAiProvider, string>;

/** Libellé du moteur, indexé par fournisseur. */
export const MANUAL_AI_PROVIDER_LABELS = Object.fromEntries(
  MANUAL_AI_PROVIDERS.map((option) => [option.value, option.label]),
) as Record<ManualAiProvider, string>;

export interface AiSettings {
  ai_provider: AiProvider;
  provider_label: string;
  deepseek_api_key: string;
  deepseek_model: string;
  anthropic_api_key: string;
  anthropic_model: string;
  gemini_model: string;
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
  gemini_model?: string;
  manual_ai_provider?: ManualAiProvider;
}

/** Modèle à utiliser pour le moteur IA choisi en mode copier / coller. */
export function manualAiModel(settings: AiSettings, provider: ManualAiProvider): string {
  switch (provider) {
    case 'claude':
      return settings.anthropic_model;
    case 'gemini':
      return settings.gemini_model;
    default:
      return settings.deepseek_model;
  }
}
