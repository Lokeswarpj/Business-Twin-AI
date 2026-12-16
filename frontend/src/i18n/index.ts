import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

const resources = {
  en: {
    translation: {
      appName: 'Business Twin AI',
      tagline: 'Simulate before you borrow. Predict before you invest.',
      demoBanner: 'Independent hackathon prototype • Demo data • Not an official Paytm product, credit score, or licensed lender',
      nav: {
        welcome: 'Welcome',
        dashboard: 'Dashboard',
        twin: 'Digital Twin',
        whatIf: 'What-if Lab',
        credit: 'Smart Credit',
        cashFlow: 'Cash Flow',
        inventory: 'Inventory',
        stressTests: 'Stress Tests',
        assistant: 'AI Assistant',
        privacy: 'Privacy & Data',
        reports: 'Reports & Model',
      },
      common: {
        merchantProfile: 'Merchant Profile',
        language: 'Language',
        aiOn: 'ML Forecast: ON',
        aiOff: 'AI-Off Ablation',
        logout: 'Sign Out',
        loading: 'Loading...',
        consentRequired: 'Explicit Consent Required',
        goToPrivacy: 'Manage Consent in Privacy Centre',
        noApplyClaim: 'Illustrative simulation only — no loan application or disbursement.',
      },
      scopes: {
        sales_forecast: 'Sales & Demand Forecasting',
        expense_analysis: 'Expense & Cash-Bridge Analysis',
        inventory_analysis: 'Inventory & SKU Analysis',
        debt_simulation: 'Credit & Monte Carlo Simulation',
        partner_share: 'One-Time Mock Lender Handoff',
      },
    },
  },
  hi: {
    translation: {
      appName: 'बिज़नेस ट्विन AI',
      tagline: 'उधार लेने से पहले सिमुलेट करें। निवेश से पहले अनुमान लगाएं।',
      demoBanner: 'स्वतंत्र हैकथॉन प्रोटोटाइप • केवल सिंथेटिक डेमो डेटा • आधिकारिक उत्पाद या ऋण स्वीकृति नहीं',
      nav: {
        welcome: 'स्वागत',
        dashboard: 'डैशबोर्ड',
        twin: 'डिजिटल ट्विन',
        whatIf: 'व्हाट-इफ़ लैब',
        credit: 'स्मार्ट क्रेडिट',
        cashFlow: 'कैश फ़्लो',
        inventory: 'इन्वेंटरी',
        stressTests: 'स्ट्रेस टेस्ट',
        assistant: 'AI सहायक',
        privacy: 'गोपनीयता और डेटा',
        reports: 'रिपोर्ट और मॉडल',
      },
      common: {
        merchantProfile: 'व्यापारी प्रोफ़ाइल',
        language: 'भाषा',
        aiOn: 'ML पूर्वानुमान: चालू',
        aiOff: 'AI-बंद तुलना',
        logout: 'साइन आउट',
        loading: 'लोड हो रहा है...',
        consentRequired: 'स्पष्ट सहमति आवश्यक है',
        goToPrivacy: 'Privacy Centre में सहमति प्रबंधित करें',
        noApplyClaim: 'केवल उदाहरण सिमुलेशन — कोई वास्तविक ऋण आवेदन या वितरण नहीं।',
      },
      scopes: {
        sales_forecast: 'बिक्री और मांग पूर्वानुमान',
        expense_analysis: 'खर्च और कैश-ब्रिज विश्लेषण',
        inventory_analysis: 'इन्वेंटरी और SKU विश्लेषण',
        debt_simulation: 'क्रेडिट और मोंटे कार्लो सिमुलेशन',
        partner_share: 'एक-बार मॉक लेंडर हैंडऑफ़',
      },
    },
  },
  kn: {
    translation: {
      appName: 'ಬಿಸಿನೆಸ್ ಟ್ವಿನ್ AI',
      tagline: 'ಸಾಲ ಪಡೆಯುವ ಮೊದಲು ಸಿಮ್ಯುಲೇಟ್ ಮಾಡಿ. ಹೂಡಿಕೆ ಮಾಡುವ ಮೊದಲು ಊಹಿಸಿ.',
      demoBanner: 'ಸ್ವತಂತ್ರ ಹ್ಯಾಕಥಾನ್ ಮಾದರಿ • ಸಿಂಥೆಟಿಕ್ ಡೆಮೊ ಡೇಟಾ ಮಾತ್ರ • ಅಧಿಕೃತ ಸೇವೆ ಅಥವಾ ಸಾಲದ ಅನುಮೋದನೆ ಅಲ್ಲ',
      nav: {
        welcome: 'ಸ್ವಾಗತ',
        dashboard: 'ಡ್ಯಾಶ್‌ಬೋರ್ಡ್',
        twin: 'ಡಿಜಿಟಲ್ ಟ್ವಿನ್',
        whatIf: 'ವಾಟ್-ಇಫ್ ಲ್ಯಾಬ್',
        credit: 'ಸ್ಮಾರ್ಟ್ ಕ್ರೆಡಿಟ್',
        cashFlow: 'ನಗದು ಹರಿವು',
        inventory: 'ದಾಸ್ತಾನು',
        stressTests: 'ಒತ್ತಡ ಪರೀಕ್ಷೆ',
        assistant: 'AI ಸಹಾಯಕ',
        privacy: 'ಗೌಪ್ಯತೆ ಮತ್ತು ಡೇಟಾ',
        reports: 'ವರದಿಗಳು ಮತ್ತು ಮಾದರಿ',
      },
      common: {
        merchantProfile: 'ವ್ಯಾಪಾರಿ ಪ್ರೊಫೈಲ್',
        language: 'ಭಾಷೆ',
        aiOn: 'ML ಮುನ್ಸೂಚನೆ: ಚಾಲಿತ',
        aiOff: 'AI-ಆಫ್ ಹೋಲಿಕೆ',
        logout: 'ಸೈನ್ ಔಟ್',
        loading: 'ಲೋಡ್ ಆಗುತ್ತಿದೆ...',
        consentRequired: 'ಸ್ಪಷ್ಟ ಸಮ್ಮತಿ ಅಗತ್ಯವಿದೆ',
        goToPrivacy: 'Privacy Centre ನಲ್ಲಿ ಸಮ್ಮತಿ ನಿರ್ವಹಿಸಿ',
        noApplyClaim: 'ಉದಾಹರಣೆ ಸಿಮ್ಯುಲೇಶನ್ ಮಾತ್ರ — ಯಾವುದೇ ನಿಜವಾದ ಸಾಲದ ಅರ್ಜಿ ಇಲ್ಲ.',
      },
      scopes: {
        sales_forecast: 'ಮಾರಾಟ ಮತ್ತು ಬೇಡಿಕೆ ಮುನ್ಸೂಚನೆ',
        expense_analysis: 'ವೆಚ್ಚ ಮತ್ತು ನಗದು-ಸೇತುವೆ ವಿಶ್ಲೇಷಣೆ',
        inventory_analysis: 'ದಾಸ್ತಾನು ಮತ್ತು SKU ವಿಶ್ಲೇಷಣೆ',
        debt_simulation: 'ಕ್ರೆಡಿಟ್ ಮತ್ತು ಮಾಂಟೆ ಕಾರ್ಲೋ ಸಿಮ್ಯುಲೇಶನ್',
        partner_share: 'ಒಂದು-ಬಾರಿ ಮಾಕ್ ಲೆಂಡರ್ ಹ್ಯಾಂಡ್‌ಆಫ್',
      },
    },
  },
};

i18n.use(initReactI18next).init({
  resources,
  lng: 'en',
  fallbackLng: 'en',
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;
