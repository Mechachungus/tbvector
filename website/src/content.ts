export type PartNodeName =
  | 'part_05_arm_mount'
  | 'part_06_top_cover'
  | 'part_rpi'
  | 'part_07_front_module'
  | 'part_electronics'
  | 'part_body'
  | 'part_08_bottom_plate';

export interface PartSpec {
  id: PartNodeName;
  stepNumber: number; // Sequential 1..7 visible UI numbering
  badgeColor: string;
  title: string; // English title; original Indonesian source name in comment
  description: string;
  /** Offset in glTF Y-up meters (converted from Blender Z-up mm). */
  explodeOffset: [number, number, number];
  /** Optional first-stage slide vector (used by Front module to clear housing before lifting). */
  preSlideOffset?: [number, number, number];
  /** Camera position in glTF world meters when focused during scroll tour. */
  focusCamPos: [number, number, number];
  /** Camera look-at offset from the part's exploded center. */
  focusTargetOffset: [number, number, number];
  /** Separated local surface anchor in glTF world meters when assembled (prevents hotspot overlap). */
  hotspotWorldPos: [number, number, number];
}

export interface SectionSpec {
  id: '05' | '06' | '07' | '08';
  buttonLabel: string;
  title: string;
  accentColor: string;
  description: string;
  shownNode: string;
  removedNode: string;
  /** Part nodes hidden while this cross-section is active. Lower body cut replaces three nodes together. */
  replacesNodes: PartNodeName[];
  /** Slide delta applied to the removed half in glTF meters. */
  removedSlide: [number, number, number];
  cameraPos: [number, number, number];
  cameraTarget: [number, number, number];
}

export const SITE_META = {
  brand: 'TBVector',
  tagline: 'Acoustic Cough Screening Concept',
  navLinks: [
    { label: 'Overview', href: '#hero' },
    { label: 'Architecture', href: '#explode' },
    { label: '3D Demo', href: '#demo' },
    { label: 'How to Use', href: '#how-to-use' },
    { label: '3D Explorer', href: '#explorer' },
    { label: 'Use Cases', href: '#business' },
    { label: 'Making Of', href: '#making' },
    { label: 'Credits', href: '#credits' },
  ],
};

export const HERO_CONTENT = {
  eyebrow: 'ITS Surabaya · Grafika Komputer 2026 · UMKM Partner: TBVector',
  headline: 'Detect coughs early, in the places people gather.',
  subline:
    'An AI-driven audio-visual screening unit from DnP Lab ITS that classifies TB-like coughs and localizes who coughed in under one second—without consumables, sputum, or cloud uploads.',
  scrollCue: 'Scroll to explore internal hardware',
  statusIdleLabel: 'Idle — Acoustic monitoring ready',
};

export const PARTS: PartSpec[] = [
  {
    // Original Blender source: "05 | Lengan dan dudukan suction cup"
    id: 'part_05_arm_mount',
    stepNumber: 1,
    badgeColor: '#dc2626',
    title: 'Suction Cup Arm and Mount',
    description: 'Holds the device on glass or another smooth surface, with a jointed arm for aiming it.',
    // Blender mm (0, -82, +244) -> glTF (+X, +Z, -Y) meters: (0, +0.244, +0.082)
    explodeOffset: [0, 0.244, 0.082],
    focusCamPos: [0.24, 0.34, 0.24],
    focusTargetOffset: [0, 0.01, -0.02],
    hotspotWorldPos: [-0.012, 0.044, -0.074],
  },
  {
    // Original Blender source: "06 | Penutup atas"
    id: 'part_06_top_cover',
    stepNumber: 2,
    badgeColor: '#d97706',
    title: 'Top Cover',
    description: 'Closes the housing and carries the rounded joint where the arm attaches.',
    // Blender mm (0, 0, +182) -> glTF (0, +0.182, 0)
    explodeOffset: [0, 0.182, 0],
    focusCamPos: [0.22, 0.27, 0.28],
    focusTargetOffset: [0, 0, 0],
    hotspotWorldPos: [0.056, 0.022, 0.058],
  },
  {
    // Original Blender source: "Papan Raspberry Pi"
    id: 'part_rpi',
    stepNumber: 3,
    badgeColor: '#475569',
    title: 'Raspberry Pi Board',
    description: 'The onboard computer, planned to run cough detection.',
    // Blender mm (0, 0, +145) -> glTF (0, +0.145, 0)
    explodeOffset: [0, 0.145, 0],
    focusCamPos: [0.16, 0.21, 0.23],
    focusTargetOffset: [0, 0, 0],
    hotspotWorldPos: [0.018, -0.014, 0.072],
  },
  {
    // Original Blender source: "07 | Modul depan"
    id: 'part_07_front_module',
    stepNumber: 4,
    badgeColor: '#0d9488',
    title: 'Front Module',
    description: 'Listens for coughs and shows the result. In this concept the display turns red when a cough is detected.',
    // Blender mm (-24, -55, +173); slides -55 mm Blender Y (+0.055 m glTF Z) first
    explodeOffset: [-0.024, 0.173, 0.055],
    preSlideOffset: [0, 0, 0.055],
    focusCamPos: [0.17, 0.19, 0.36],
    focusTargetOffset: [0, 0, 0],
    hotspotWorldPos: [0.015, -0.027, 0.153],
  },
  {
    // Original Blender source: "Rangkaian elektronik bawah"
    id: 'part_electronics',
    stepNumber: 5,
    badgeColor: '#64748b',
    title: 'Lower Electronics Circuit',
    description: 'Pin headers and small components that sit below the main board.',
    // Blender mm (0, 0, +106) -> glTF (0, +0.106, 0)
    explodeOffset: [0, 0.106, 0],
    focusCamPos: [0.19, 0.14, 0.26],
    focusTargetOffset: [0, 0, 0],
    hotspotWorldPos: [-0.026, -0.044, 0.092],
  },
  {
    // Original Blender source: "Bodi utama"
    id: 'part_body',
    stepNumber: 6,
    badgeColor: '#334155',
    title: 'Main Body',
    description: 'The shell that holds the board, with a front opening for the display module.',
    explodeOffset: [0, 0, 0],
    focusCamPos: [0.24, 0.06, 0.30],
    focusTargetOffset: [0, 0, 0],
    hotspotWorldPos: [-0.045, -0.016, 0.048],
  },
  {
    // Original Blender source: "08 | Pelat bawah"
    id: 'part_08_bottom_plate',
    stepNumber: 7,
    badgeColor: '#2563eb',
    title: 'Bottom Plate',
    description: 'Covers the opening underneath the main body.',
    // Blender mm (0, 0, -60) -> glTF (0, -0.060, 0)
    explodeOffset: [0, -0.060, 0],
    focusCamPos: [0.20, -0.04, 0.28],
    focusTargetOffset: [0, 0, 0],
    hotspotWorldPos: [0.042, -0.061, 0.086],
  },
];

export const CROSS_SECTIONS: SectionSpec[] = [
  {
    // Original reference slice 05
    id: '05',
    buttonLabel: 'Arm & mount',
    title: 'Arm & Suction Mount Cut',
    accentColor: '#dc2626',
    description: 'A section through the arm shows how the suction cup, joints and device bracket connect.',
    shownNode: 'section_05_shown',
    removedNode: 'section_05_removed',
    replacesNodes: ['part_05_arm_mount'],
    removedSlide: [0.06, 0.02, -0.02],
    cameraPos: [0.22, 0.14, 0.16],
    cameraTarget: [0.0, 0.01, -0.05],
  },
  {
    // Original reference slice 06
    id: '06',
    buttonLabel: 'Top cover',
    title: 'Top Cover Cut',
    accentColor: '#d97706',
    description: 'Half of the top cover is removed to show the Raspberry Pi seated just below it.',
    shownNode: 'section_06_shown',
    removedNode: 'section_06_removed',
    replacesNodes: ['part_06_top_cover'],
    removedSlide: [0.06, 0.03, 0],
    cameraPos: [0.21, 0.16, 0.22],
    cameraTarget: [0.01, -0.01, 0.07],
  },
  {
    // Original reference slice 07
    id: '07',
    buttonLabel: 'Front module',
    title: 'Front Module Cut',
    accentColor: '#0d9488',
    description: 'The cut opens the front housing, showing the recess and posts that hold the listening and display module.',
    shownNode: 'section_07_shown',
    removedNode: 'section_07_removed',
    replacesNodes: ['part_07_front_module'],
    removedSlide: [0, 0.01, 0.055],
    cameraPos: [0.16, 0.04, 0.30],
    cameraTarget: [0.01, -0.025, 0.135],
  },
  {
    // Original reference slice 08 (replaces body, bottom plate, and lower electronics together)
    id: '08',
    buttonLabel: 'Lower body',
    title: 'Lower Body Cut',
    accentColor: '#2563eb',
    description: 'A side view of the housing walls, bottom plate, board and front module stacked in place.',
    shownNode: 'section_08_shown',
    removedNode: 'section_08_removed',
    replacesNodes: ['part_body', 'part_08_bottom_plate', 'part_electronics'],
    removedSlide: [0.07, -0.02, 0.02],
    cameraPos: [0.23, -0.03, 0.22],
    cameraTarget: [0.01, -0.03, 0.075],
  },
];

export const DEMO_SECTION_CONTENT = {
  eyebrow: 'Scene 1 — Interactive 3D Environment',
  title: 'See It in Action',
  badge: 'Interactive Three.js simulation',
  caption:
    'Explore the reception room in real time. Press Play to watch the visitor walk in and cough at the same mark, adjust TBVector placement relative to its 1 m × 90° (quarter-circle) detection cone, switch camera POVs, or tune clinic lighting.',
  transcript:
    'Interactive scene guide: A visitor walks across the reception lobby toward the glass triage partition and pauses to cough at 2.33 s. When TBVector is positioned and aimed so the visitor’s mouth falls within 1.0 m inside the 90° front cone (±45°), the front LED shifts from green to red and flags "Cough detected". Moving or rotating the device outside that 1 m quarter-circle misses the cough.',
};

export interface HowToStep {
  id: 'instruct' | 'cough' | 'result';
  step: string;
  actor: string;
  title: string;
  detail: string;
}

export const HOW_TO_USE_CONTENT = {
  eyebrow: 'How to Use',
  title: 'How a Screening Works',
  subtitle:
    'A medical professional guides every screening. The patient only needs to cough once into the device.',
  badge: 'Concept workflow',
  steps: [
    {
      id: 'instruct',
      step: '01',
      actor: 'Medical professional',
      title: 'Explain what to do',
      detail:
        'A medical professional stands with the patient at the device and explains the steps: where to stand, which way to face, and when to cough.',
    },
    {
      id: 'cough',
      step: '02',
      actor: 'Professional & patient',
      title: 'Step back, then cough',
      detail:
        'The professional steps about one metre away from the device. The patient then coughs into the front of the device.',
    },
    {
      id: 'result',
      step: '03',
      actor: 'TBVector',
      title: 'Read the result',
      detail:
        'TBVector picks up the cough and shows whether it found signs of tuberculosis: green for no signs of TB, red for possible TB.',
    },
  ] as HowToStep[],
  note:
    'TBVector is a screening concept, not a diagnosis. A red result means the patient should have a confirmatory TB test.',
};

export const EXPLORER_CONTENT = {
  eyebrow: 'Try It Yourself',
  title: 'Inspect Parts & Cut Views',
  subtitle:
    'Tap any part on the model to isolate it, switch to Cut views to slice inside, or trigger an illustrative cough cue.',
  simulationBadge: 'Concept animation, not a live detection',
  detectedBadge: 'Cough detected',
  partsDefaultCaption: 'Tap any part to isolate it.',
  cutViewsDefaultCaption: 'Choose a cut to see inside the device.',
  cutViewNote: 'The near half is sliced away to show the inside.',
};

export interface BusinessCard {
  id: string;
  venue: string;
  problem: string;
  solution: string;
  metricLabel: string;
  metricValue: string;
}

export const BUSINESS_CONTENT = {
  eyebrow: 'Deployment Scenarios · Real TBVector Context',
  title: 'Designed for Shared Indoor Environments',
  subtitle:
    'Indonesia recorded 1.09 million estimated TB cases in 2025 (~222,000 unrecorded). Passive on-device acoustic triage helps high-footfall venues identify suspected coughs early.',
  flowTitle: 'Five-Stage Edge Detection Pipeline',
  flowSteps: [
    { step: '01', label: '4-Mic Capture', detail: '4× INMP441 MEMS array (50 Hz–15 kHz) + OAK-D Lite camera with ESP32 sync' },
    { step: '02', label: 'LSTM Cough AI', detail: 'Bandpass & MFCC features run on Raspberry Pi 5 (90.65% accuracy, <1 s)' },
    { step: '03', label: 'DoA & Vision', detail: 'TDOA triangulation (87% DoA) + YOLOv10s pose lock onto the cougher' },
    { step: '04', label: 'Staff Screening', detail: 'Flags triage alert on local nurse dashboard; zero raw audio/video uploaded' },
  ],
  cards: [
    {
      id: 'clinics',
      venue: 'Clinics & Hospitals',
      problem:
        'Outpatient clinic waits average 3h 27m (exceeding Kemenkes’s 60-min standard), while a Semarang study reported 23.6% latent TB among 195 screened staff.',
      solution:
        'Mounts on reception glass or walls to screen waiting rooms passively before undiagnosed patients expose others in crowded queues.',
      metricLabel: 'Validation Stage',
      metricValue: 'TRL 6 -> 7 (RSUA)',
    },
    {
      id: 'schools',
      venue: 'Schools & Campuses',
      problem:
        'Untreated active TB carries a 62-day median diagnostic delay (30 days before care), infecting 10–15 close contacts per year indoors.',
      solution:
        'Suction-cup point-of-care stations screen students or visitors in under 60 seconds with zero sputum collection, lab reagents, or disposables.',
      metricLabel: 'Edge Inference',
      metricValue: '< 1 s / cough',
    },
    {
      id: 'offices',
      venue: 'Factories & Workplaces',
      problem:
        'Portable X-ray ($20K–$100K/unit) and reactive symptom checks miss early coughs across multi-thousand-worker facilities and offices.',
      solution:
        'Continuous 60 m² passive monitoring detects cough direction of arrival in rooms up to 69 dB ambient noise for timely clinic referral.',
      metricLabel: 'Effective Area',
      metricValue: '60 m² / unit',
    },
    {
      id: 'transit',
      venue: 'Public Transport & ACF',
      problem:
        'Molecular cartridges like GeneXpert ($7.97–$14.90/test) require lab staff and cannot continuously screen rapid passenger turnover.',
      solution:
        'Self-contained Raspberry Pi 5 edge inference screens at <$0.01 marginal cost per screening with zero personal media leaving the device.',
      metricLabel: 'Clinical Dataset',
      metricValue: '36,428 records',
    },
  ] as BusinessCard[],
};

export interface MakingCard {
  id: string;
  stage: string;
  title: string;
  image: string;
  fallbackImage?: string;
  alt: string;
  caption: string;
}

export const MAKING_CONTENT = {
  eyebrow: 'Computer Graphics Breakdown',
  title: 'How We Made It',
  subtitle:
    'Every visual on this page comes directly from our Blender production pipeline and real-time Three.js WebGL renderer.',
  comparisonTitle: 'CAD Wireframe vs. Shaded Exploded Assembly',
  comparisonCaption:
    'Compare the centered un-decimated CAD wireframe (193,072 polygons) against the idle-state EEVEE render from the exact same camera.',
  comparisonDragHint: 'Drag the handle to compare.',
  cards: [
    {
      id: 'man-wireframe',
      stage: '1 · Character Mesh',
      title: 'Low-Poly Character Modeling',
      image: '/img/making/man-wireframe.webp',
      alt: 'Wireframe overlay on the 784-polygon low-poly human character mesh',
      caption:
        'A clean 784-polygon humanoid character keeps scene playback lightweight while reading clearly from wide reception angles and close-up detection shots.',
    },
    {
      id: 'rig',
      stage: '2 · Skeletal Rig & Retargeting',
      title: 'CoughRig & Mixamo Walk Retargeting',
      image: '/img/making/rig.webp',
      alt: 'CoughRig 29 deform bones rendered inside translucent low-poly character mesh',
      caption:
        'The animated character uses the CoughRig skeleton (deform bones). The walk cycle was retargeted from a Mixamo animation relative to rest poses, stripped of root forward drift, matched to room travel speed, and sequenced before the cough action in Blender NLA.',
    },
    {
      id: 'device-wireframe',
      stage: '3 · Hardware Asset',
      title: 'Hierarchical Device Modeling',
      image: '/img/making/exploded-wire.webp',
      alt: 'Wireframe render of the seven separated TBVector hardware components',
      caption:
        'Seven modular component groups preserved in metric space so CAD geometry explodes cleanly along Y-up axes without intersecting.',
    },
    {
      id: 'lighting',
      stage: '4 · Lookdev & Lighting',
      title: 'EEVEE Area & Sun Lighting',
      image: '/img/making/lighting-setup.webp',
      alt: 'Cutaway overview of the clinic room showing ceiling area lights and window sun light',
      caption:
        'Three-point interior illumination combining overhead ceiling area lights, soft window fill, and angled directional sun key light rendered with Blender EEVEE.',
    },
    {
      id: 'cross-section',
      stage: '5 · Internal Cutaways',
      title: 'Boolean Slicing & Custom Shaders',
      image: '/img/making/cross-section.webp',
      alt: 'Cross-section render showing colored cut face over Raspberry Pi board',
      caption:
        'Pre-sliced internal pairs retain distinct cut-surface materials paired with animated slide-away motion and a custom GLSL acoustic ring shader in Three.js.',
    },
    {
      id: 'exploded',
      stage: '6 · Real-Time Delivery',
      title: 'Draco GLB & Three.js WebGL',
      image: '/img/making/exploded-shaded.webp',
      alt: 'Exploded TBVector render matched to the real-time Three.js scroll experience',
      caption:
        'Consolidating ~200 CAD materials down to 21 clean PBR slots while preserving the display, status LED, and cut-surface shaders keeps the full interactive GLB at 1.26 MB.',
    },
  ] as MakingCard[],
};

export const CREDITS_CONTENT = {
  eyebrow: 'Project Credits',
  title: 'Course & UMKM Partner Information',
  fields: [
    { label: 'Team Members', value: 'Melvan, Steven, Adriel' },
    { label: 'Course', value: 'Grafika Komputer (2026) — Final Project' },
    { label: 'Lecturer', value: 'Wijayanti Nurul Khotimah, S.Kom., M.Sc., Ph.D.' },
    { label: 'Institution', value: 'Institut Teknologi Sepuluh Nopember (ITS), Surabaya' },
    { label: 'UMKM Partner', value: 'TBVector · DnP Lab ITS (lunaarafatul@gmail.com)' },
    { label: 'Repository', value: 'github.com/Mechachungus/tbvector' },
  ],
  disclaimer:
    'TBVector hardware and clinical research (RS UNAIR & RSUD Dungus Madiun, BRIN RIIM grant) belong to the TBVector team at DnP Lab ITS. This interactive 3D showcase was developed for Grafika Komputer 2026; simulated detection animations on this site are illustrative.',
};
