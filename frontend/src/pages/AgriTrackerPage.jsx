import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CalendarCheck2,
  Droplets,
  CloudRain,
  Volume2,
  VolumeX,
  Building,
  Sprout,
  Layers,
  ShieldCheck,
  Calendar,
  Sparkles,
  ArrowLeft,
  ArrowRight
} from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';
import { useAuth } from '../contexts/AuthContext';
import SmartCropTrackerPanel from '../components/SmartCropTrackerPanel';

// Pre-configured agronomic crop lifecycles for Tamil Nadu districts
const CROP_TEMPLATES = {
  groundnut: {
    id: 'groundnut',
    name: 'Groundnut (நிலக்கடலை)',
    name_ta: 'நிலக்கடலை',
    variety: 'VRI 2 / TMV 7 / Dharani',
    category: 'Oilseed',
    total_days: 105,
    water_req_mm: 450,
    stages: [
      { id: 1, name: 'Sowing & Germination', name_ta: 'விதைப்பு மற்றும் முளைப்பு', start_day: 1, end_day: 10 },
      { id: 2, name: 'Vegetative Growth', name_ta: 'செடி வளர்ச்சிப் பருவம்', start_day: 11, end_day: 35 },
      { id: 3, name: 'Flowering & Pegging', name_ta: 'பூக்கும் மற்றும் விழுது பாய்தல்', start_day: 36, end_day: 60 },
      { id: 4, name: 'Pod Formation & Filling', name_ta: 'காய் பிடிக்கும் பருவம்', start_day: 61, end_day: 85 },
      { id: 5, name: 'Maturation & Harvest', name_ta: 'முதிர்ச்சி மற்றும் அறுவடை', start_day: 86, end_day: 105 }
    ],
    irrigations: [
      { id: 'i1', day: 1, stage: 'Sowing Irrigation (விதைப்பு நீர்)' },
      { id: 'i2', day: 5, stage: 'Life Irrigation (உயிர் தண்ணீர்)' },
      { id: 'i3', day: 20, stage: 'Vegetative Irrigation (வளர்ச்சி நீர்)' },
      { id: 'i4', day: 38, stage: 'Flowering Irrigation (பூக்கும் பருவம்)' },
      { id: 'i5', day: 52, stage: 'Pegging Irrigation (விழுது பாயும் நீர்)' },
      { id: 'i6', day: 70, stage: 'Pod Filling Irrigation (காய் வளர்ச்சி)' },
      { id: 'i7', day: 88, stage: 'Maturation Irrigation (பருப்பு முதிர்ச்சி)' }
    ],
    fertilizers: [
      {
        id: 'f1',
        day: 1,
        stage: 'Basal Application (அடி உரம்)',
        dosage: '5 tonnes FYM + 40 kg DAP + 25 kg MOP + 100 kg Neem cake / acre',
        dosage_ta: '5 டன் தொழுவுரம் + 40 கிலோ DAP + 25 கிலோ பொட்டாஷ் + 100 கிலோ வேப்பம் புண்ணாக்கு / ஏக்கர்'
      },
      {
        id: 'f2',
        day: 25,
        stage: 'Top Dressing 1 (முதல் மேலுரம்)',
        dosage: '20 kg Urea + 80 kg Gypsum / acre',
        dosage_ta: '20 கிலோ யூரியா + 80 கிலோ ஜிப்சம் / ஏக்கர்'
      },
      {
        id: 'f3',
        day: 45,
        stage: 'Flower Booster (பூ பூக்கும் சமயம்)',
        dosage: '2 kg Groundnut Wonder in 200 L water + 200 g Borax / acre',
        dosage_ta: '2 கிலோ நிலக்கடலை வொண்டர் + 200 கிராம் போரான் (200 லி நீரில்) / ஏக்கர்'
      },
      {
        id: 'f4',
        day: 65,
        stage: 'Pod Hardening (காய் முற்றும் சமயம்)',
        dosage: '2 kg MOP in 200 L water / acre',
        dosage_ta: '2 கிலோ பொட்டாஷ் (200 லிட்டர் நீரில்) / ஏக்கர்'
      }
    ]
  },
  paddy: {
    id: 'paddy',
    name: 'Paddy / Rice (நெல்)',
    name_ta: 'நெல்',
    variety: 'ADT 43 / CR 1009 / ASD 16',
    category: 'Cereal',
    total_days: 120,
    water_req_mm: 1100,
    stages: [
      { id: 1, name: 'Transplanting & Anchor', name_ta: 'நடவு மற்றும் வேர் பிடித்தல்', start_day: 1, end_day: 20 },
      { id: 2, name: 'Active Tillering', name_ta: 'தூர்கட்டும் பருவம்', start_day: 21, end_day: 45 },
      { id: 3, name: 'Panicle Initiation', name_ta: 'கதிர் உருவாகும் பருவம்', start_day: 46, end_day: 75 },
      { id: 4, name: 'Grain Filling', name_ta: 'பால் பிடிக்கும் மற்றும் தானிய நிரம்பல்', start_day: 76, end_day: 100 },
      { id: 5, name: 'Harvest & Ripening', name_ta: 'முதிர்ச்சி மற்றும் அறுவடை', start_day: 101, end_day: 120 }
    ],
    irrigations: [
      { id: 'pi1', day: 1, stage: 'Transplanting Submergence (நடவு நீர்)' },
      { id: 'pi2', day: 10, stage: 'Seedling Establishment (உயிர் நீர்)' },
      { id: 'pi3', day: 25, stage: 'Tillering Irrigation (தூர்கட்டும் நீர்)' },
      { id: 'pi4', day: 48, stage: 'Panicle Irrigation (கதிர் உருவாகும் நீர்)' },
      { id: 'pi5', day: 78, stage: 'Milking Stage (பால் பிடிக்கும் நீர்)' }
    ],
    fertilizers: [
      {
        id: 'pf1',
        day: 1,
        stage: 'Basal Application (நடவு அடி உரம்)',
        dosage: '10 tonnes FYM + 50 kg DAP + 20 kg Potash + 10 kg Zinc Sulphate / acre',
        dosage_ta: '10 டன் தொழுவுரம் + 50 கிலோ DAP + 20 கிலோ பொட்டாஷ் + 10 கிலோ துத்தநாக சல்பேட் / ஏக்கர்'
      },
      {
        id: 'pf2',
        day: 25,
        stage: 'Active Tillering Booster (தூர்கட்டும் பருவம்)',
        dosage: '35 kg Urea + 15 kg Potash / acre',
        dosage_ta: '35 கிலோ யூரியா + 15 கிலோ பொட்டாஷ் / ஏக்கர்'
      },
      {
        id: 'pf3',
        day: 50,
        stage: 'Panicle Initiation (கதிர் உருவாகும் சமயம்)',
        dosage: '25 kg Urea + 15 kg Potash / acre',
        dosage_ta: '25 கிலோ யூரியா + 15 கிலோ பொட்டாஷ் / ஏக்கர்'
      }
    ]
  },
  blackgram: {
    id: 'blackgram',
    name: 'Black Gram (உளுந்து)',
    name_ta: 'உளுந்து',
    variety: 'VBN 6 / VBN 8 / CO 6',
    category: 'Pulse',
    total_days: 70,
    water_req_mm: 300,
    stages: [
      { id: 1, name: 'Germination & Seedling', name_ta: 'முளைப்பு மற்றும் நாற்று', start_day: 1, end_day: 12 },
      { id: 2, name: 'Vegetative Branching', name_ta: 'கிளைக்கும் பருவம்', start_day: 13, end_day: 28 },
      { id: 3, name: 'Flowering & Pod Setting', name_ta: 'பூக்கும் மற்றும் காய் பிடிக்கும் பருவம்', start_day: 29, end_day: 50 },
      { id: 4, name: 'Pod Maturity & Picking', name_ta: 'முதிர்ச்சி மற்றும் காய் பறித்தல்', start_day: 51, end_day: 70 }
    ],
    irrigations: [
      { id: 'bi1', day: 1, stage: 'Sowing Irrigation (விதைப்பு நீர்)' },
      { id: 'bi2', day: 4, stage: 'Life Irrigation (உயிர் தண்ணீர்)' },
      { id: 'bi3', day: 22, stage: 'Branching Irrigation (கிளைக்கும் சமயம்)' },
      { id: 'bi4', day: 40, stage: 'Pod Setting Irrigation (காய் பிடிக்கும் பருவம்)' }
    ],
    fertilizers: [
      {
        id: 'bf1',
        day: 1,
        stage: 'Basal Seed Enrichment (அடி உரம் & விதை நேர்த்தி)',
        dosage: '5 tonnes FYM + 25 kg DAP + 12 kg Potash / acre',
        dosage_ta: '5 டன் தொழுவுரம் + 25 கிலோ DAP + 12 கிலோ பொட்டாஷ் / ஏக்கர்'
      },
      {
        id: 'bf2',
        day: 30,
        stage: 'Pulse Wonder Foliar Spray (பூ உதிராமல் இருக்க)',
        dosage: '2 kg TNAU Pulse Wonder in 200 L water / acre',
        dosage_ta: '2 கிலோ தமிழ்நாடு வேளாண் பல்கலை உளுந்து வொண்டர் (200 லி நீரில்) / ஏக்கர்'
      }
    ]
  }
};

// =========================================================================
// Dynamic Scaling & Agronomy Utilities based on User-Confirmed Acres & Soil
// =========================================================================

// Scale fertilizer dosages dynamically based on the farm's acreage
export const scaleDosageText = (dosageText, acres) => {
  if (!dosageText || !acres || acres <= 0) return dosageText;
  if (acres === 1) return dosageText;

  // Scale numbers followed by common units (tonnes, ton, kg, g, L, litres, ml, டன், கிலோ, கிராம், லிட்டர்)
  const scaled = dosageText.replace(
    /(\d+(?:\.\d+)?)\s*(tonnes?|tons?|kg|g|liters?|litres?|L|ml|டன்|கிலோ|கிராம்|லிட்டர்|மில்லி)/gi,
    (match, numStr, unit) => {
      const num = parseFloat(numStr);
      if (isNaN(num)) return match;
      const scaledVal = num * acres;
      const formatted = Number.isInteger(scaledVal)
        ? scaledVal.toString()
        : scaledVal.toFixed(1).replace(/\.0$/, '');
      return `${formatted} ${unit}`;
    }
  );

  return scaled
    .replace(/\/\s*acre/gi, `(for ${acres} Acres)`)
    .replace(/\/\s*ஏக்கர்/gi, `(${acres} ஏக்கருக்கு)`);
};

// Calculate total water requirement in Liters and Lakhs
export const calculateTotalWaterLiters = (waterReqMm, acres) => {
  const mm = Number(waterReqMm) || 450;
  const ac = Number(acres) || 1.0;
  // 1 mm water on 1 acre = 4,046.86 Liters
  const totalLiters = Math.round(mm * ac * 4047);
  const lakhLiters = (totalLiters / 100000).toFixed(1);
  return {
    liters: totalLiters,
    formatted_en: `${lakhLiters} Lakh Liters (${mm} mm for ${ac} ac)`,
    formatted_ta: `${lakhLiters} லட்சம் லிட்டர் (${ac} ஏக்கருக்கு ${mm} மி.மீ)`
  };
};

// Dynamic agronomic advice tailored to confirmed soil type
export const getSoilAgronomyGuide = (soilType, lang) => {
  const s = (soilType || '').toLowerCase();
  if (s.includes('black') || s.includes('கரிசல்')) {
    return {
      texture: lang === 'ta' ? 'அதிக களிமண் கொண்ட கரிசல் மண்' : 'Heavy Clay Black Cotton Soil',
      drainage: lang === 'ta' ? 'மெதுவான வடிகால், அதிக ஈரப்பதம் தாங்கும்' : 'Slow drainage, high moisture retention',
      water_strategy: lang === 'ta' ? '10-12 நாட்களுக்கு ஒருமுறை ஆழமாக நீர் பாய்ச்சவும். அதிக நீர் தேங்கினால் வேர் அழுகல் ஏற்படும்.' : 'Deep watering every 10-12 days. Prevent waterlogging to protect roots.',
      fertilizer_tip: lang === 'ta' ? 'பொட்டாஷ் சத்து போதுமானது; பாஸ்பரஸ் மற்றும் ஜிப்சம் இடுவது அவசியமாகும்.' : 'Rich in Potassium; ensure adequate Phosphorous and Gypsum.'
    };
  }
  if (s.includes('clay') || s.includes('களிமண்')) {
    return {
      texture: lang === 'ta' ? 'களிமண் (Clayey Soil)' : 'Fine Clay Texture',
      drainage: lang === 'ta' ? 'குறைந்த வடிகால் வசதி' : 'Restricted internal drainage',
      water_strategy: lang === 'ta' ? 'பாசன இடைவெளியை நீட்டிக்கவும் (8-10 நாட்கள்). வடிநீர் வாய்க்கால் அமைக்கவும்.' : 'Extended irrigation cycle (8-10 days). Maintain drainage channels.',
      fertilizer_tip: lang === 'ta' ? 'மட்கிய தொழுவுரம் மற்றும் மண்புழு உரம் இட்டு மண்ணின் காற்றோட்டத்தை அதிகரிக்கவும்.' : 'Apply FYM and vermicompost to improve aeration and tilth.'
    };
  }
  if (s.includes('alluvial') || s.includes('loam') || s.includes('வண்டல்')) {
    return {
      texture: lang === 'ta' ? 'வண்டல் மண் / செழுமையான இருமண்' : 'Alluvial Fertile Loam',
      drainage: lang === 'ta' ? 'சிறந்த சமச்சீர் வடிகால் மற்றும் ஈரப்பதம்' : 'Optimal balanced drainage & moisture retention',
      water_strategy: lang === 'ta' ? '7-8 நாட்களுக்கு ஒருமுறை சீரான பாசனம் செய்யவும்.' : 'Regular 7-8 day irrigation cycle.',
      fertilizer_tip: lang === 'ta' ? 'பரிந்துரைக்கப்பட்ட NPK உரங்களை சமச்சீராக 3 தவணைகளாக இடவும்.' : 'Apply balanced NPK split in 3 recommended intervals.'
    };
  }
  // Default: Red Sandy Loam / செம்மண்
  return {
    texture: lang === 'ta' ? 'செம்மண் மற்றும் மணற்பாங்கான சரளை மண்' : 'Red Sandy Loam / Gravelly Loam',
    drainage: lang === 'ta' ? 'விரைவான வடிகால் (Quick drainage)' : 'Fast draining, high aeration',
    water_strategy: lang === 'ta' ? 'மண் விரைவாக உலர்வதால் 5-7 நாட்களுக்கு ஒருமுறை மிதமான பாசனம் செய்யவும்.' : 'Frequent light irrigations (every 5-7 days) due to fast infiltration.',
    fertilizer_tip: lang === 'ta' ? 'நுண்ணூட்டங்கள் வடிந்துவிடாமல் இருக்க தொழுவுரம் (FYM) மற்றும் வேப்பம் புண்ணாக்குடன் கலந்து இடவும்.' : 'Mix fertilizers with FYM & neem cake to prevent nutrient leaching.'
  };
};

// Generates dynamic lifecycle if another crop was tracked from Crop Explorer
const getCropLifecycle = (cropData) => {
  if (!cropData) return CROP_TEMPLATES.groundnut;
  const name = (cropData.name || '').toLowerCase();
  const tamilName = cropData.tamil_name || cropData.name || '';

  if (name.includes('groundnut') || name.includes('peanut') || tamilName.includes('நிலக்கடலை')) {
    return CROP_TEMPLATES.groundnut;
  }
  if (name.includes('paddy') || name.includes('rice') || tamilName.includes('நெல்')) {
    return CROP_TEMPLATES.paddy;
  }
  if (name.includes('black') || name.includes('urad') || name.includes('pulse') || tamilName.includes('உளுந்து')) {
    return CROP_TEMPLATES.blackgram;
  }

  // Dynamic template for any custom crop from Crop Explorer catalog
  const totalDays = cropData.duration_days_avg || 100;
  const waterReq = cropData.water_req_mm || 450;
  return {
    id: cropData.id || name,
    name: cropData.name,
    name_ta: cropData.tamil_name || cropData.name,
    variety: cropData.variety || 'Recommended TNAU Variety',
    category: cropData.category || 'Field Crop',
    total_days: totalDays,
    water_req_mm: waterReq,
    stages: [
      { id: 1, name: 'Sowing & Germination', name_ta: 'விதைப்பு மற்றும் முளைப்பு', start_day: 1, end_day: Math.max(10, Math.round(totalDays * 0.1)) },
      { id: 2, name: 'Vegetative Growth', name_ta: 'செடி வளர்ச்சிப் பருவம்', start_day: Math.max(11, Math.round(totalDays * 0.1) + 1), end_day: Math.round(totalDays * 0.35) },
      { id: 3, name: 'Flowering & Podding', name_ta: 'பூக்கும் & காய் பிடிக்கும் பருவம்', start_day: Math.round(totalDays * 0.35) + 1, end_day: Math.round(totalDays * 0.75) },
      { id: 4, name: 'Maturation & Harvest', name_ta: 'முதிர்ச்சி மற்றும் அறுவடை', start_day: Math.round(totalDays * 0.75) + 1, end_day: totalDays }
    ],
    irrigations: [
      { id: 'di1', day: 1, stage: 'Sowing Irrigation (விதைப்பு நீர்)' },
      { id: 'di2', day: Math.round(totalDays * 0.08), stage: 'Life Irrigation (உயிர் தண்ணீர்)' },
      { id: 'di3', day: Math.round(totalDays * 0.25), stage: 'Vegetative Irrigation (வளர்ச்சி நீர்)' },
      { id: 'di4', day: Math.round(totalDays * 0.5), stage: 'Flowering Irrigation (பூக்கும் பருவம்)' },
      { id: 'di5', day: Math.round(totalDays * 0.75), stage: 'Maturation Irrigation (காய் வளர்ச்சி)' }
    ],
    fertilizers: [
      {
        id: 'df1',
        day: 1,
        stage: 'Basal Application (அடி உரம்)',
        dosage: 'FYM 5 tonnes + DAP 40 kg + Potash 25 kg / acre',
        dosage_ta: '5 டன் தொழுவுரம் + 40 கிலோ DAP + 25 கிலோ பொட்டாஷ் / ஏக்கர்'
      },
      {
        id: 'df2',
        day: Math.round(totalDays * 0.25),
        stage: 'Top Dressing 1 (முதல் மேலுரம்)',
        dosage: 'Urea 30 kg / acre',
        dosage_ta: '30 கிலோ யூரியா / ஏக்கர்'
      },
      {
        id: 'df3',
        day: Math.round(totalDays * 0.5),
        stage: 'Booster Top Dressing (இரண்டாம் மேலுரம்)',
        dosage: '1% Micronutrient Foliar Spray / acre',
        dosage_ta: '1% நுண்ணூட்டக் கரைசல் தெளிப்பு / ஏக்கர்'
      }
    ]
  };
};

export default function AgriTrackerPage() {
  const { lang } = useLanguage();
  const { user } = useAuth();
  const navigate = useNavigate();

  const initialDistrict = user?.registered_location?.district || user?.district || 'Thanjavur';

  const [selectedDistrict, setSelectedDistrict] = useState(initialDistrict);

  // Sync if user in AuthContext updates or logs in
  useEffect(() => {
    const userDist = user?.registered_location?.district || user?.district;
    if (userDist && userDist !== selectedDistrict) {
      setSelectedDistrict(userDist);
    }
  }, [user]);
  const [currentDay, setCurrentDay] = useState(18);
  const [rainfallAmountMm, setRainfallAmountMm] = useState(0.0); // Default clear/dry (0 mm)
  const [speaking, setSpeaking] = useState(false);

  // User requirement: ONLY what we clicked 'Track' on in Crop Explorer must be present in Agri Tracker!
  const [trackedCropsList, setTrackedCropsList] = useState(() => {
    try {
      const savedList = localStorage.getItem('agrisense_tracked_crops_list');
      if (savedList) return JSON.parse(savedList);
      const savedSingle = localStorage.getItem('agrisense_tracked_crop');
      return savedSingle ? [JSON.parse(savedSingle)] : [];
    } catch (e) {
      return [];
    }
  });

  const [selectedTrackedItem, setSelectedTrackedItem] = useState(() => {
    try {
      const savedList = localStorage.getItem('agrisense_tracked_crops_list');
      if (savedList) {
        const parsed = JSON.parse(savedList);
        if (parsed.length > 0) return parsed[0];
      }
      const savedSingle = localStorage.getItem('agrisense_tracked_crop');
      return savedSingle ? JSON.parse(savedSingle) : null;
    } catch (e) {
      return null;
    }
  });

  // Flow: First show ONLY the crop name card. Only when clicked, show the next tracking page!
  const [isTrackingActive, setIsTrackingActive] = useState(false);

  // Rain condition: Only show indication if rain exceeds 20.0 mm
  const isHeavyRain = rainfallAmountMm > 20.0;

  // Sync tracked crops from localStorage and events
  useEffect(() => {
    const handleUpdate = () => {
      try {
        const savedList = localStorage.getItem('agrisense_tracked_crops_list');
        if (savedList) {
          const parsed = JSON.parse(savedList);
          setTrackedCropsList(parsed);
          if (parsed.length > 0 && !selectedTrackedItem) {
            setSelectedTrackedItem(parsed[0]);
          }
          return;
        }
        const savedSingle = localStorage.getItem('agrisense_tracked_crop');
        if (savedSingle) {
          const parsed = JSON.parse(savedSingle);
          setTrackedCropsList([parsed]);
          if (!selectedTrackedItem) setSelectedTrackedItem(parsed);
        } else {
          setTrackedCropsList([]);
        }
      } catch (e) {
        setTrackedCropsList([]);
      }
    };

    handleUpdate();
    window.addEventListener('agrisense_tracked_crop_updated', handleUpdate);
    window.addEventListener('storage', handleUpdate);
    return () => {
      window.removeEventListener('agrisense_tracked_crop_updated', handleUpdate);
      window.removeEventListener('storage', handleUpdate);
    };
  }, []);

  const activeCrop = selectedTrackedItem
    ? getCropLifecycle(selectedTrackedItem.crop)
    : (trackedCropsList.length > 0 ? getCropLifecycle(trackedCropsList[0].crop) : CROP_TEMPLATES.groundnut);

  const activeDistrict = selectedTrackedItem?.district || selectedDistrict;

  // Active Stage
  const currentStage = activeCrop.stages.find(
    (s) => currentDay >= s.start_day && currentDay <= s.end_day
  ) || activeCrop.stages[0];

  const daysRemaining = Math.max(0, activeCrop.total_days - currentDay);
  const progressPct = Math.min(100, Math.round((currentDay / activeCrop.total_days) * 100));

  // Voice speech synthesis
  const handleVoiceGuidance = () => {
    if (!('speechSynthesis' in window)) {
      alert(lang === 'ta' ? 'உங்கள் உலாவியில் குரல் வசதி இல்லை.' : 'Voice speech not supported on this browser.');
      return;
    }

    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }

    let speechText = '';
    if (lang === 'ta') {
      speechText = `வணக்கம் விவசாயி! இன்று உங்கள் ${activeCrop.name_ta} பயிரின் ${currentDay}-வது நாள். பருவம்: ${currentStage.name_ta}. `;
      if (isHeavyRain) {
        speechText += `கவனம்! ${activeDistrict} மாவட்டத்தில் ${rainfallAmountMm} மில்லிமீட்டர் கனமழை பதிவாகியுள்ளது. எனவே இன்று மோட்டார் போட வேண்டாம். நிலத்தில் நல்ல ஈரப்பதம் உள்ளது. 4 நாட்களுக்கு தண்ணீர் விடத் தேவையில்லை. மோட்டார் கரண்ட் மிச்சமாகும்! `;
      } else {
        speechText += `வானிலை சீராக உள்ளது. அட்டவணைப்படி தண்ணீர் பாய்ச்சவும். `;
      }
      speechText += `அடுத்த உரம் 25-வது நாளில் இட வேண்டும்.`;
    } else {
      speechText = `Hello Farmer! Today is day ${currentDay} for your ${activeCrop.name}. Stage: ${currentStage.name}. `;
      if (isHeavyRain) {
        speechText += `Attention! ${rainfallAmountMm} millimeters of heavy rain has been recorded in ${activeDistrict}. Do not turn on your irrigation motor today. Natural rain provides enough moisture. Next watering is postponed by 4 days. You save pump electricity! `;
      } else {
        speechText += `Weather is clear. Proceed with scheduled irrigation. `;
      }
      speechText += `Your next fertilizer is due on day 25.`;
    }

    const utterance = new SpeechSynthesisUtterance(speechText);
    utterance.lang = lang === 'ta' ? 'ta-IN' : 'en-IN';
    utterance.rate = 0.95;

    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);

    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  // =========================================================================
  // VIEW 1: FIRST ONLY SHOW THE CROP NAME (ONLY crops clicked Track in Crop Explorer!)
  // Only when clicked, open the next tracking page!
  // =========================================================================
  if (!isTrackingActive) {
    return (
      <div className="space-y-6 pb-12 animate-in fade-in-50">
        {/* Header */}
        <div className="bg-white rounded-2xl p-4 sm:p-6 border border-slate-200 shadow-sm space-y-2">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-emerald-50 text-[#238636] text-[11px] font-bold border border-emerald-200">
            <Building className="w-3.5 h-3.5" />
            <span>{activeDistrict} District</span>
          </div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <CalendarCheck2 className="w-6 h-6 sm:w-7 sm:h-7 text-[#238636]" />
            <span>{lang === 'ta' ? 'அக்ரி டிராக்கர் (பயிர் வழிகாட்டி)' : 'Agri Tracker'}</span>
          </h1>
        </div>

        {/* Empty State: If no crop has been tracked in Crop Explorer yet */}
        {trackedCropsList.length === 0 ? (
          <div className="bg-white rounded-2xl p-12 text-center border border-slate-200 shadow-sm space-y-3">
            <div className="w-16 h-16 rounded-2xl bg-emerald-50 text-[#238636] flex items-center justify-center mx-auto mb-2 border border-emerald-100">
              <Sprout className="w-8 h-8" />
            </div>
            <h2 className="text-xl font-black text-slate-900">
              {lang === 'ta' ? 'கண்காணிக்கப்படும் பயிர்கள் எதுவும் இல்லை' : 'No Crops Being Tracked Yet'}
            </h2>
            <p className="text-xs text-slate-500 max-w-md mx-auto leading-relaxed font-medium">
              {lang === 'ta'
                ? 'பயிர் எக்ஸ்ப்ளோரருக்குச் சென்று நீங்கள் சாகுபடி செய்ய விரும்பும் பயிரில் "Track Plan 🚀" கிளிக் செய்யவும். அந்த பயிர் மட்டுமே இங்கு தோன்றும்.'
                : 'Go to Crop Explorer and click "Track Plan 🚀" on the crop you want to cultivate. Only that crop will be present here in Agri Tracker.'}
            </p>
            <div className="pt-2">
              <button
                type="button"
                onClick={() => navigate('/crop-explorer')}
                className="px-5 py-2.5 rounded-xl bg-[#238636] hover:bg-emerald-700 text-white text-xs font-bold transition shadow-sm cursor-pointer"
              >
                {lang === 'ta' ? 'பயிர் எக்ஸ்ப்ளோரருக்குச் செல் 🚀' : 'Go to Crop Explorer 🚀'}
              </button>
            </div>
          </div>
        ) : (
          /* ONLY crops clicked Track in Crop Explorer are displayed here! */
          <div className="space-y-3">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider block">
              {lang === 'ta' ? 'Crop Explorer-ல் நீங்கள் தேர்வுசெய்த பயிர்:' : 'Your Tracked Crop from Crop Explorer:'}
            </span>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
              {trackedCropsList.map((item, index) => {
                const crop = item.crop;
                const cropDist = item.district || activeDistrict;
                const lifecycle = getCropLifecycle(crop);

                return (
                  <div
                    key={crop.id || index}
                    onClick={() => {
                      setSelectedTrackedItem(item);
                      setSelectedDistrict(cropDist);
                      setIsTrackingActive(true);
                    }}
                    className="p-6 rounded-2xl border border-[#238636]/60 bg-gradient-to-br from-emerald-50/80 via-white to-emerald-50/30 transition-all cursor-pointer group shadow-xs hover:shadow-md ring-2 ring-[#238636]/20"
                  >
                    <div className="flex items-center justify-between mb-3">
                      <span className="text-2xl">🌱</span>
                      <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-600 text-white shadow-2xs flex items-center gap-1">
                        <span className="w-1.5 h-1.5 rounded-full bg-white animate-pulse" />
                        <span>{lang === 'ta' ? 'செயலில் உள்ளது ⏳' : 'On Process ⏳'}</span>
                      </span>
                    </div>

                    <h3 className="text-lg font-black text-slate-900 group-hover:text-[#238636] transition leading-snug">
                      {lang === 'ta' ? (crop.tamil_name || crop.name) : crop.name}
                    </h3>

                    <p className="text-xs text-slate-500 font-semibold mt-1">
                      {cropDist} District • {lifecycle.total_days} {lang === 'ta' ? 'நாட்கள் திட்டம்' : 'Days Plan'}
                    </p>

                    {item.area_acres && (
                      <div className="mt-2.5 flex items-center gap-1.5 flex-wrap text-xs font-bold text-slate-700">
                        <span className="px-2 py-0.5 rounded-md bg-emerald-100/80 text-[#238636] border border-emerald-200">
                          🌾 {item.area_acres} {lang === 'ta' ? 'ஏக்கர்' : 'Acres'}
                        </span>
                        {item.soil_type && (
                          <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 border border-slate-200 truncate">
                            {item.soil_type}
                          </span>
                        )}
                        <span className="px-2 py-0.5 rounded-md bg-sky-50 text-sky-700 border border-sky-200 text-[11px]">
                          💧 {calculateTotalWaterLiters(lifecycle.water_req_mm, item.area_acres)[lang === 'ta' ? 'formatted_ta' : 'formatted_en']}
                        </span>
                      </div>
                    )}

                    <div className="mt-5 pt-3.5 border-t border-slate-100 flex items-center justify-between text-xs font-bold text-[#238636]">
                      <span>{lang === 'ta' ? 'சாகுபடி அட்டவணையைப் பார்க்க' : 'View Tracking Schedule'}</span>
                      <ArrowRight className="w-4 h-4 group-hover:translate-x-1.5 transition-transform" />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    );
  }

  // =========================================================================
  // VIEW 2: NEXT TRACKING PAGE (Shown ONLY when the crop name is clicked!)
  // =========================================================================
  const confirmedAcres = Number(selectedTrackedItem?.area_acres || 1.0);
  const confirmedSoil = selectedTrackedItem?.soil_type || 'Red Sandy Loam';
  const waterMetrics = calculateTotalWaterLiters(activeCrop.water_req_mm, confirmedAcres);
  const soilGuide = getSoilAgronomyGuide(confirmedSoil, lang);

  return (
    <div className="space-y-6 pb-12 animate-in fade-in-50">
      {/* 1. Header with Back Button */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-3 sm:space-y-4">
        {/* Top Control Bar: Back Button & District Location Tag */}
        <div className="flex items-center justify-between gap-2.5 flex-wrap">
          <button
            type="button"
            onClick={() => setIsTrackingActive(false)}
            className="px-3.5 py-1.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 active:bg-slate-200 text-slate-700 text-xs font-bold flex items-center gap-1.5 transition cursor-pointer shadow-2xs"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{lang === 'ta' ? 'பயிர்கள் பட்டியல் (Back)' : 'Back to Crops'}</span>
          </button>

          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-emerald-50 text-[#238636] text-[11px] font-bold border border-emerald-200 shrink-0">
            <Building className="w-3.5 h-3.5" />
            <span>{activeDistrict} District</span>
          </div>
        </div>

        {/* Title */}
        <div>
          <h1 className="text-lg sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2 leading-snug">
            <CalendarCheck2 className="w-5 h-5 sm:w-6 sm:h-6 text-[#238636] shrink-0" />
            <span>{lang === 'ta' ? activeCrop.name_ta : activeCrop.name} - {lang === 'ta' ? 'சாகுபடி அட்டவணை' : 'Tracking Schedule'}</span>
          </h1>
        </div>
      </div>

      {/* 2. Simple Crop Summary Strip */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-emerald-200/80 shadow-xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs px-2.5 py-1 rounded-lg bg-emerald-600 text-white font-extrabold">
              Day {currentDay} / {activeCrop.total_days}
            </span>
            <span className="text-xs font-bold text-slate-800 px-2.5 py-1 rounded-lg bg-emerald-50 border border-emerald-200">
              🌱 {lang === 'ta' ? currentStage.name_ta : currentStage.name}
            </span>
            <span className="text-xs font-bold text-slate-700 px-2.5 py-1 rounded-lg bg-slate-100">
              {confirmedAcres} {lang === 'ta' ? 'ஏக்கர்' : confirmedAcres === 1 ? 'Acre' : 'Acres'} • {confirmedSoil}
            </span>
          </div>

          <button
            type="button"
            onClick={handleVoiceGuidance}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition flex items-center gap-1.5 cursor-pointer ${
              speaking
                ? 'bg-rose-600 border-rose-600 text-white animate-pulse'
                : 'bg-white hover:bg-emerald-50 text-emerald-800 border-emerald-300'
            }`}
          >
            {speaking ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5 text-[#238636]" />}
            <span>{speaking ? (lang === 'ta' ? 'நிறுத்து' : 'Stop') : (lang === 'ta' ? 'கேட்க 🔊' : 'Listen 🔊')}</span>
          </button>
        </div>

        <div className="w-full bg-slate-100 rounded-full h-2 overflow-hidden">
          <div
            className="bg-[#238636] h-2 rounded-full transition-all duration-300"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      {/* 3. Unified Beginner-Friendly Schedule, Sensors & Rain Updates */}
      <SmartCropTrackerPanel
        cropId={activeCrop.id || activeCrop.name}
        cropName={activeCrop.name}
        district={activeDistrict}
        soilType={confirmedSoil}
        acres={confirmedAcres}
        totalDays={activeCrop.total_days}
        lang={lang}
      />
    </div>
  );
}
