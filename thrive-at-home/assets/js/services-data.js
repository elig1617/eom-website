/*
 * Thrive at Home Institute — services catalog + eligibility rules.
 *
 * Each service has plain-language copy (used on services.html) and a
 * `match(a)` rule used by the eligibility checker (check.html).
 * `match` returns a short "why you may qualify" sentence, or null.
 *
 * IMPORTANT: results are educational screening only. Final eligibility is
 * always determined by a licensed provider and the person's health plan.
 */
(function () {
  const CHRONIC = ["heart", "copd", "diabetes", "bp", "dementia", "neuro", "cancer", "kidney", "mood"];

  function helpers(a) {
    const cov = new Set(a.coverage || []);
    const cond = new Set(a.conditions || []);
    const need = new Set(a.needs || []);
    const medicare = cov.has("medicare") || cov.has("ma") || cov.has("dual");
    const medicaid = cov.has("medicaid") || cov.has("dual");
    const injury = cov.has("nofault") || cov.has("wc");
    const anyCoverage = cov.size > 0;
    const chronicCount = CHRONIC.filter((c) => cond.has(c)).length;
    const age65 = a.age === "65plus";
    return { cov, cond, need, medicare, medicaid, injury, anyCoverage, chronicCount, age65 };
  }

  const SERVICES = [
    {
      id: "home-health",
      icon: "🩺", tone: "",
      category: "care",
      name: "Home Health Nursing",
      short: "A licensed nurse visits your home to check on your recovery, manage medications, care for wounds, and teach you and your family what to watch for.",
      who: "People recovering from a hospital stay, surgery, injury, or a change in a health condition who find it hard to leave home.",
      covered: "Medicare, Medicare Advantage, Medicaid, most private plans, no-fault & workers' comp",
      cost: "Medicare pays 100% for eligible home health visits — no copay.",
      match(a) {
        const h = helpers(a);
        const trigger = h.cond.has("hospital") || h.cond.has("surgery_joint") || h.cond.has("fall_injury") ||
          h.cond.has("stroke") || h.cond.has("wound") || h.cond.has("heart") || h.cond.has("copd");
        if (h.need.has("homebound") && (trigger || h.chronicCount > 0)) return "Leaving home is hard for you and you have a condition that needs skilled care.";
        if (trigger && (h.cond.has("hospital") || h.cond.has("surgery_joint") || h.cond.has("wound"))) return "A recent hospital stay, surgery, or wound often qualifies for nursing visits at home.";
        if (h.injury && h.cond.has("fall_injury")) return "Your injury coverage typically includes medically necessary home care.";
        return null;
      },
      priority: (a) => helpers(a).need.has("homebound"),
    },
    {
      id: "therapy",
      icon: "🦵", tone: "coral",
      category: "care",
      name: "Physical, Occupational & Speech Therapy at Home",
      short: "Licensed therapists come to you to rebuild strength, balance, and walking (PT), everyday skills like bathing and dressing (OT), and speech or swallowing (speech therapy).",
      who: "Anyone recovering from a fall, injury, joint replacement, stroke, or illness — or who is getting weaker or less steady.",
      covered: "Medicare, Medicare Advantage, Medicaid, private plans, no-fault & workers' comp",
      cost: "Covered in full under the Medicare home health benefit when eligible; Part B outpatient therapy has a 20% coinsurance.",
      match(a) {
        const h = helpers(a);
        if (h.cond.has("surgery_joint")) return "Therapy after a joint replacement or surgery is a standard covered service.";
        if (h.cond.has("stroke")) return "Stroke recovery commonly includes physical, occupational, and speech therapy.";
        if (h.cond.has("fall_injury")) return "After a fall or injury, therapy helps you heal and prevents the next fall.";
        if (h.need.has("mobility") || h.cond.has("neuro")) return "Trouble walking or with balance is a key reason therapy is approved.";
        return null;
      },
      priority: (a) => { const h = helpers(a); return h.cond.has("surgery_joint") || h.cond.has("stroke") || h.cond.has("fall_injury"); },
    },
    {
      id: "aide",
      icon: "🤝", tone: "sun",
      category: "care",
      name: "Home Health Aide & Personal Care",
      short: "A trained aide helps with bathing, dressing, grooming, using the bathroom, and moving safely around the house.",
      who: "People who need hands-on help with daily activities. Medicare covers part-time aide visits alongside skilled care; Medicaid and many plans can cover ongoing personal care hours.",
      covered: "Medicare (with skilled care), Medicaid, some Medicare Advantage plans, VA, no-fault & workers' comp",
      cost: "Often $0 through Medicare or Medicaid when eligible.",
      match(a) {
        const h = helpers(a);
        if (!h.need.has("adl")) return null;
        if (h.medicaid) return "Medicaid can cover regular personal care hours for people who need help with daily activities.";
        if (h.medicare) return "With skilled home health care, Medicare also covers part-time aide visits for bathing and dressing.";
        if (h.cov.has("va")) return "The VA offers home health aide and homemaker services to eligible Veterans.";
        if (h.injury) return "Injury coverage may pay for attendant care when your doctor orders it.";
        return "You told us you need help with daily activities — we'll help find coverage for an aide.";
      },
      priority: (a) => helpers(a).need.has("adl"),
    },
    {
      id: "family-caregiver-pay",
      icon: "💛", tone: "coral",
      category: "family",
      name: "Get Paid to Care for a Loved One",
      short: "Many state Medicaid programs let you choose your own caregiver — including an adult child, relative, or friend — and pay them for the care they give.",
      who: "People with Medicaid (or who may qualify) who need help at home and have someone they trust who could be their caregiver.",
      covered: "Medicaid (consumer-directed / self-directed care programs, varies by state); some VA programs",
      cost: "Paid by the program — no cost to the family.",
      match(a) {
        const h = helpers(a);
        if ((h.medicaid || h.cov.has("unsure")) && (h.need.has("adl") || h.need.has("caregiver"))) return "With Medicaid, a family member may be able to be paid as your caregiver.";
        if (h.cov.has("va") && h.need.has("caregiver")) return "VA caregiver programs can provide a stipend and support to family caregivers.";
        return null;
      },
    },
    {
      id: "doctor-visits",
      icon: "🏠", tone: "",
      category: "doctor",
      name: "Doctor House Calls & Telehealth Visits",
      short: "See a doctor, nurse practitioner, or specialist without leaving home — by video, by phone, or in person at your door. We'll set it up.",
      who: "Everyone. Especially helpful when getting to appointments is hard, after a hospital stay, or when you need a new prescription or referral.",
      covered: "Medicare, Medicare Advantage, Medicaid, most private plans, VA",
      cost: "Usually your normal office-visit copay.",
      match(a) {
        const h = helpers(a);
        if (h.need.has("homebound") || h.need.has("transport")) return "Getting to appointments is hard — a doctor can come to you or meet by video.";
        if (h.cond.has("hospital")) return "A follow-up visit soon after leaving the hospital lowers the chance of going back.";
        return "Anyone can arrange a telehealth visit — it's the first step to getting services ordered.";
      },
      priority: (a) => { const h = helpers(a); return h.need.has("homebound") || h.need.has("transport"); },
    },
    {
      id: "transitional",
      icon: "🏥", tone: "sun",
      category: "doctor",
      name: "After-Hospital Care Coordination",
      short: "In the first 30 days after leaving a hospital or rehab, a care team reviews your medications, schedules follow-ups, and makes sure your home services actually start.",
      who: "Anyone recently discharged from a hospital, rehab, or skilled nursing facility.",
      covered: "Medicare, Medicare Advantage, Medicaid, many private plans",
      cost: "Usual visit copay; the coordination itself is built into the visit.",
      match(a) {
        const h = helpers(a);
        return h.cond.has("hospital") ? "You recently left the hospital or rehab — the next 30 days matter most." : null;
      },
      priority: (a) => helpers(a).cond.has("hospital"),
    },
    {
      id: "ccm",
      icon: "📋", tone: "",
      category: "doctor",
      name: "Chronic Care Management",
      short: "A dedicated care team checks in with you every month by phone, keeps a care plan, coordinates your doctors and pharmacies, and is reachable 24/7.",
      who: "People living with two or more ongoing conditions such as diabetes, heart disease, COPD, high blood pressure, arthritis, or memory loss.",
      covered: "Medicare, Medicare Advantage, many Medicaid plans",
      cost: "Standard Part B coinsurance applies (often covered by supplemental insurance).",
      match(a) {
        const h = helpers(a);
        if (h.chronicCount >= 2 && (h.medicare || h.medicaid)) return "You have two or more ongoing conditions — that's the qualification for monthly care management.";
        if (h.cond.has("serious") && h.chronicCount >= 1) return "A serious ongoing condition may qualify for dedicated monthly care management.";
        return null;
      },
    },
    {
      id: "rpm",
      icon: "📲", tone: "coral",
      category: "doctor",
      name: "Remote Health Monitoring",
      short: "Simple, connected devices — blood pressure cuff, scale, glucose meter, pulse oximeter — send readings to your care team, who call if something looks off.",
      who: "People with high blood pressure, heart failure, diabetes, COPD, or kidney disease.",
      covered: "Medicare, Medicare Advantage, many Medicaid and private plans",
      cost: "Devices are typically provided at no charge; standard coinsurance may apply.",
      match(a) {
        const h = helpers(a);
        const hit = ["bp", "heart", "diabetes", "copd", "kidney"].find((c) => h.cond.has(c));
        if (!hit) return null;
        const label = { bp: "high blood pressure", heart: "a heart condition", diabetes: "diabetes", copd: "a breathing condition", kidney: "kidney disease" }[hit];
        return `With ${label}, daily readings your care team can watch help catch problems early.`;
      },
    },
    {
      id: "equipment",
      icon: "🦽", tone: "sun",
      category: "equipment",
      name: "Medical Equipment & Supplies",
      short: "Walkers, canes, wheelchairs, hospital beds, shower chairs, oxygen, CPAP, diabetic testing supplies, continuous glucose monitors, and wound-care supplies delivered to your door.",
      who: "Anyone whose doctor orders equipment for use at home.",
      covered: "Medicare Part B, Medicare Advantage, Medicaid, private plans, no-fault & workers' comp",
      cost: "Medicare typically pays 80% after the Part B deductible; Medicaid often covers in full.",
      match(a) {
        const h = helpers(a);
        const items = [];
        if (h.need.has("mobility") || h.cond.has("fall_injury") || h.cond.has("surgery_joint") || h.cond.has("stroke")) items.push("mobility aids");
        if (h.cond.has("copd")) items.push("oxygen or breathing equipment");
        if (h.cond.has("diabetes")) items.push("diabetic supplies or a glucose monitor");
        if (h.cond.has("wound")) items.push("wound-care supplies");
        if (h.need.has("adl")) items.push("bathroom safety equipment");
        if (!items.length) return null;
        return "You may qualify for " + items.join(", ") + ".";
      },
    },
    {
      id: "home-safety",
      icon: "🛁", tone: "",
      category: "equipment",
      name: "Fall Prevention & Home Safety",
      short: "A home safety review, balance training, and — depending on your plan — grab bars, railings, ramps, and other changes that make home safer.",
      who: "Anyone who has fallen, feels unsteady, lives alone, or is afraid of falling.",
      covered: "Therapy via Medicare/Medicaid; home modifications via many Medicare Advantage plans, Medicaid waivers, VA, and local aging programs",
      cost: "Varies — often $0 through Medicaid, VA, or Medicare Advantage extras.",
      match(a) {
        const h = helpers(a);
        if (h.cond.has("fall_injury")) return "You've had a fall or injury — preventing the next one is a top priority.";
        if (h.need.has("mobility") || (h.need.has("alone") && h.age65)) return "Feeling unsteady or living alone makes a safer home especially important.";
        return null;
      },
    },
    {
      id: "dementia",
      icon: "🧠", tone: "coral",
      category: "family",
      name: "Dementia Care & Caregiver Respite",
      short: "Support for people living with memory loss and the families who care for them: a care navigator, caregiver training, a 24/7 support line, and — in many programs — paid respite hours so the caregiver can rest.",
      who: "People with Alzheimer's or another dementia, and their family caregivers.",
      covered: "Medicare (including the CMS GUIDE dementia program where available), Medicaid, VA",
      cost: "Often $0 or standard coinsurance; respite benefits vary by program.",
      match(a) {
        const h = helpers(a);
        return h.cond.has("dementia") ? "Memory loss qualifies for specialized dementia care programs — including support for the caregiver." : null;
      },
      priority: (a) => helpers(a).cond.has("dementia"),
    },
    {
      id: "caregiver-support",
      icon: "🫶", tone: "sun",
      category: "family",
      name: "Family Caregiver Training & Support",
      short: "Practical training for family caregivers — safe transfers, medications, wound care, managing behaviors — plus respite care and counseling so you don't burn out.",
      who: "Spouses, adult children, and friends caring for someone at home.",
      covered: "Medicare (caregiver training services), Medicaid waivers, VA caregiver programs, the National Family Caregiver Support Program",
      cost: "Often $0; some services have standard coinsurance.",
      match(a) {
        const h = helpers(a);
        if (h.need.has("caregiver")) return "You told us the caregiver is stretched thin — there's real help for that.";
        if (a.who === "loved" && (h.need.has("adl") || h.cond.has("dementia") || h.cond.has("stroke"))) return "As the person giving care, you may qualify for training and respite support.";
        return null;
      },
    },
    {
      id: "meds",
      icon: "💊", tone: "",
      category: "doctor",
      name: "Medication Review & Management",
      short: "A pharmacist or nurse reviews all of your prescriptions, checks for dangerous combinations, simplifies your schedule, and sets you up with pill packs or reminders.",
      who: "People taking several medications, or who have trouble keeping them straight.",
      covered: "Medicare Part D (Medication Therapy Management), Medicare Advantage, Medicaid, home health nursing",
      cost: "Usually $0.",
      match(a) {
        const h = helpers(a);
        if (h.need.has("meds")) return "Trouble keeping track of medications is exactly what a medication review solves.";
        if (h.chronicCount >= 3) return "With several ongoing conditions, a full medication review is recommended.";
        return null;
      },
    },
    {
      id: "behavioral",
      icon: "🌤️", tone: "coral",
      category: "doctor",
      name: "Emotional Health & Counseling at Home",
      short: "Talk with a licensed counselor or psychiatric provider by video or phone. Help for depression, anxiety, grief, and loneliness — common after an injury or illness.",
      who: "Anyone feeling down, anxious, isolated, or overwhelmed.",
      covered: "Medicare, Medicare Advantage, Medicaid, private plans, VA",
      cost: "Usual visit copay; annual depression screening is free under Medicare.",
      match(a) {
        const h = helpers(a);
        if (h.cond.has("mood")) return "You mentioned feeling down or anxious — counseling by phone or video is covered.";
        if (h.need.has("alone") && h.chronicCount >= 1) return "Living alone with a health condition can be isolating — support is available.";
        return null;
      },
    },
    {
      id: "ma-extras",
      icon: "🎁", tone: "sun",
      category: "benefits",
      name: "Medicare Advantage Extra Benefits",
      short: "Many Medicare Advantage plans include extras people never use: grocery or over-the-counter allowances, meal delivery after a hospital stay, rides, dental, vision, hearing aids, fitness, and in-home support hours.",
      who: "People enrolled in a Medicare Advantage plan (benefits vary by plan).",
      covered: "Medicare Advantage plans",
      cost: "Included in your plan — often $0.",
      match(a) {
        const h = helpers(a);
        if (h.cov.has("ma") || h.cov.has("dual")) return "Your plan likely includes extra benefits you may not be using — we'll help you find them.";
        return null;
      },
    },
    {
      id: "rides",
      icon: "🚐", tone: "",
      category: "benefits",
      name: "Free Rides to Medical Appointments",
      short: "Non-emergency transportation to doctor visits, therapy, dialysis, and the pharmacy.",
      who: "People who don't drive or can't easily get to appointments.",
      covered: "Medicaid (all states), many Medicare Advantage plans, VA, no-fault & workers' comp, local aging programs",
      cost: "Usually $0.",
      match(a) {
        const h = helpers(a);
        if (!h.need.has("transport")) return null;
        if (h.medicaid) return "Medicaid covers rides to medical appointments.";
        if (h.cov.has("ma")) return "Many Medicare Advantage plans include rides to appointments.";
        if (h.injury) return "Injury coverage often reimburses travel to treatment.";
        return "Local programs and some plans offer rides — we'll help you find one.";
      },
    },
    {
      id: "meals",
      icon: "🍲", tone: "coral",
      category: "benefits",
      name: "Home-Delivered Meals",
      short: "Healthy meals delivered to your door — after a hospital stay, for specific conditions like diabetes or heart failure, or when cooking has become hard.",
      who: "Older adults and people recovering at home who have trouble shopping or cooking.",
      covered: "Many Medicare Advantage plans, Medicaid waivers, Older Americans Act programs (age 60+), VA",
      cost: "Often $0 or a suggested donation.",
      match(a) {
        const h = helpers(a);
        if (h.need.has("meals")) return "You told us cooking or shopping is hard — meal delivery may be available to you.";
        if (h.cond.has("hospital") && (h.cov.has("ma") || h.medicaid)) return "Many plans deliver meals for a few weeks after a hospital stay.";
        return null;
      },
    },
    {
      id: "cost-help",
      icon: "💵", tone: "sun",
      category: "benefits",
      name: "Help Paying Medicare Costs & Prescriptions",
      short: "State Medicare Savings Programs can pay your Part B premium and sometimes your deductibles and copays. Extra Help lowers prescription drug costs.",
      who: "People with Medicare who have limited income and savings. Many people who qualify never apply.",
      covered: "Medicare Savings Programs (through your state), Extra Help / Low-Income Subsidy (Social Security)",
      cost: "Free to apply — can save thousands per year.",
      match(a) {
        const h = helpers(a);
        if (h.need.has("afford") && (h.medicare || h.age65 || h.cov.has("unsure"))) return "You mentioned costs are hard to keep up with — you may qualify for help paying premiums and prescriptions.";
        return null;
      },
    },
    {
      id: "medicaid-waiver",
      icon: "🏡", tone: "",
      category: "benefits",
      name: "Long-Term Care at Home (Medicaid Waivers & PACE)",
      short: "Programs designed to keep people out of nursing homes: ongoing personal care, adult day programs, home modifications, emergency response buttons, and all-inclusive PACE programs.",
      who: "People who need ongoing help to live safely at home. Income and asset rules apply, but many middle-income families qualify with planning.",
      covered: "Medicaid home and community-based services, PACE (where available)",
      cost: "Usually $0 for those who qualify.",
      match(a) {
        const h = helpers(a);
        if ((h.need.has("adl") || h.cond.has("dementia")) && (h.medicaid || h.need.has("afford") || h.cov.has("unsure"))) return "Needing daily help at home is the main qualification for these programs.";
        return null;
      },
    },
    {
      id: "va",
      icon: "🎖️", tone: "coral",
      category: "benefits",
      name: "Veterans' Home Care Benefits",
      short: "VA home-based primary care, homemaker and home health aide services, caregiver support, and the Aid & Attendance pension, which adds monthly income to help pay for care.",
      who: "Veterans and surviving spouses.",
      covered: "U.S. Department of Veterans Affairs",
      cost: "Usually $0; Aid & Attendance is a monthly payment to you.",
      match(a) {
        return helpers(a).cov.has("va") ? "As a Veteran or surviving spouse, you may have home care benefits most families don't know about." : null;
      },
      priority: (a) => helpers(a).cov.has("va"),
    },
    {
      id: "injury",
      icon: "🚗", tone: "sun",
      category: "benefits",
      name: "Accident & Work-Injury Home Care",
      short: "After a car accident or on-the-job injury, no-fault and workers' compensation coverage can pay for doctor visits, therapy at home, home care aides, equipment, and travel to treatment.",
      who: "Anyone injured in a car accident or at work.",
      covered: "Auto no-fault / PIP, workers' compensation",
      cost: "Typically $0 to you when medically necessary and filed on time.",
      match(a) {
        const h = helpers(a);
        if (h.cov.has("nofault")) return "Your auto insurance (no-fault / PIP) can pay for care at home while you recover.";
        if (h.cov.has("wc")) return "Workers' compensation can pay for treatment and care at home after a work injury.";
        return null;
      },
      priority: (a) => helpers(a).injury,
    },
    {
      id: "palliative",
      icon: "🕊️", tone: "",
      category: "care",
      name: "Palliative & Hospice Care at Home",
      short: "Comfort-focused care for serious illness: symptom and pain relief, nursing visits, aide support, equipment, and emotional and spiritual support for the whole family.",
      who: "People living with a serious or advanced illness. Palliative care can begin at any stage; hospice is for when the focus shifts to comfort.",
      covered: "Medicare (hospice covered in full), Medicare Advantage, Medicaid, most private plans, VA",
      cost: "Medicare hospice: $0 for nearly all services.",
      match(a) {
        const h = helpers(a);
        if (h.cond.has("serious")) return "A serious illness qualifies for extra layers of support focused on comfort and quality of life.";
        if (h.cond.has("cancer") && h.need.has("homebound")) return "With cancer and difficulty leaving home, palliative support at home may help.";
        return null;
      },
    },
    {
      id: "wellness",
      icon: "🌱", tone: "sun",
      category: "doctor",
      name: "Free Annual Wellness Visit",
      short: "A yearly visit to build your personal prevention plan, review medications, screen for falls, memory, and depression — and the perfect moment to get home services ordered.",
      who: "Everyone with Medicare Part B (after the first 12 months).",
      covered: "Medicare, Medicare Advantage",
      cost: "$0 — no copay or deductible.",
      match(a) {
        return helpers(a).medicare ? "Everyone with Medicare gets a free yearly wellness visit — we can schedule yours at home or by video." : null;
      },
    },
  ];

  const CATEGORIES = {
    care: "Care at Home",
    doctor: "Doctors & Care Teams",
    equipment: "Equipment & Safety",
    family: "Family & Caregivers",
    benefits: "Benefits & Programs",
  };

  /* Very small ICD-10 prefix map for the optional "diagnosis code" field. */
  const ICD_MAP = [
    { re: /^I6[0-9]|^I69|^G45/, cond: "stroke", label: "Stroke / after-effects of stroke" },
    { re: /^I50|^I2[0-5]|^I4[0-9]|^I11/, cond: "heart", label: "Heart condition" },
    { re: /^I1[0-5]/, cond: "bp", label: "High blood pressure" },
    { re: /^J4[0-7]|^J96|^J84/, cond: "copd", label: "COPD / breathing condition" },
    { re: /^E1[0-4]/, cond: "diabetes", label: "Diabetes" },
    { re: /^F0[0-3]|^G30|^G31/, cond: "dementia", label: "Memory loss / dementia" },
    { re: /^G20|^G35|^G12|^G70|^G80/, cond: "neuro", label: "Parkinson's, MS, or other neurological condition" },
    { re: /^C|^D0/, cond: "cancer", label: "Cancer" },
    { re: /^N18|^N19/, cond: "kidney", label: "Kidney disease" },
    { re: /^L89|^L97|^L98\.4|^T81\.3/, cond: "wound", label: "Wound or pressure sore" },
    { re: /^Z96\.6|^Z47|^M1[67]/, cond: "surgery_joint", label: "Joint replacement / orthopedic aftercare" },
    { re: /^S|^W0|^W1|^R29\.6|^Z91\.81/, cond: "fall_injury", label: "Fall or injury" },
    { re: /^F3[2-4]|^F4[0-3]/, cond: "mood", label: "Depression or anxiety" },
    { re: /^M0[5-6]|^M1[5-9]/, cond: "neuro_arth", label: "Arthritis" },
  ];

  function codesToConditions(text) {
    const found = [];
    (text || "").toUpperCase().split(/[\s,;]+/).filter(Boolean).forEach((raw) => {
      const code = raw.replace(/[^A-Z0-9.]/g, "");
      if (!code) return;
      const hit = ICD_MAP.find((m) => m.re.test(code));
      if (hit) found.push({ code, cond: hit.cond === "neuro_arth" ? "mobility_hint" : hit.cond, label: hit.label });
      else found.push({ code, cond: null, label: null });
    });
    return found;
  }

  function evaluate(answers) {
    const out = [];
    SERVICES.forEach((s) => {
      const why = s.match(answers);
      if (why) out.push({ service: s, why, priority: s.priority ? !!s.priority(answers) : false });
    });
    out.sort((x, y) => Number(y.priority) - Number(x.priority));
    return out;
  }

  window.THRIVE = { SERVICES, CATEGORIES, evaluate, codesToConditions };
})();
