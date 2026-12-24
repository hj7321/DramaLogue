import { useLocale } from '../i18n';
import type { Language } from '../types';
import { languageNames } from './Shared';

function Flag({ language }: { language: Language }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="21" height="21" className="flag">
    {language === 'en' && <>
      <path stroke="#d74859" strokeWidth="2" d="M0 1h24M0 5h24M0 9h24M0 13h24M0 17h24M0 21h24"/>
      <path fill="#334d91" d="M0 0h12v12H0z"/>
      <path stroke="#fff" strokeDasharray="1 2" strokeWidth="1.25" d="M3 3h9M1 6h11M0 9h12"/>
    </>}
    {language === 'ja' && <circle cx="12" cy="12" r="5.8" fill="#d61b42"/>}
    {language === 'ko' && <g transform="rotate(33.69 12 12)">
      <circle cx="12" cy="12" r="5.8" fill="#ce354c"/>
      <path fill="#2555a1" d="M6.2 12a2.9 2.9 0 0 0 5.8 0a2.9 2.9 0 0 1 5.8 0a5.8 5.8 0 0 1-11.6 0"/>
      <path stroke="#19202c" strokeWidth=".86" d="M1.5 9v6M3.1 9v6M4.7 9v6M19.3 9v2.6m0 .8V15M20.9 9v2.6m0 .8V15M22.5 9v2.6m0 .8V15"/>
      <path transform="rotate(-67.38 12 12)" stroke="#19202c" strokeWidth=".86" d="M1.5 9v6M3.1 9v2.6m0 .8V15M4.7 9v6M19.3 9v2.6m0 .8V15M20.9 9v6M22.5 9v2.6m0 .8V15"/>
    </g>}
  </svg>;
}

interface Props {
  language: Language;
  onChange: (language: Language) => void;
  disabled: boolean;
}

export default function SceneIntro({ language, onChange, disabled }: Props) {
  const { t } = useLocale();
  return <section className="learn-intro" aria-labelledby="intro-heading">
    <h1 id="intro-heading">{t("한 장면에서,")}<br/> <em>{t("나의 언어로.")}
      <svg aria-hidden="true" viewBox="0 0 240 14" preserveAspectRatio="none">
        <path fill="currentColor" d="M1 10Q77-2 157 1q51 1 79 7l3 2C167 4 112 3 9 14l-7-1z"/>
      </svg>
    </em></h1>
    <p>{t("좋아하는 작품 속 표현으로 언어를 배워 보세요.")}</p>
    <div className="language-options" role="group" aria-label={t("학습 언어")}>
      {(['en', 'ja', 'ko'] as const).map(value => (
        <button key={value} disabled={disabled} onClick={() => onChange(value)} aria-pressed={language === value}>
          <Flag language={value}/>{t(languageNames[value])}
        </button>
      ))}
    </div>
  </section>;
}
