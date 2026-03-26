import { useCallback } from 'react';
import en from '../i18n/en.json';
import hi from '../i18n/hi.json';
import mr from '../i18n/mr.json';
import ta from '../i18n/ta.json';

const TRANSLATIONS = { 'English': en, 'हिंदी': hi, 'मराठी': mr, 'தமிழ்': ta };

export function useTranslation(language = 'English') {
    const t = useCallback(
        (key) => TRANSLATIONS[language]?.[key] || TRANSLATIONS['English'][key] || key,
        [language]
    );
    return { t };
}
