/**
 * Client-side product/service context helper matching backend `product_context.py`.
 * Never infers category solely from brand name alone.
 */
export function detectProductContext({ productName = '', category = '', notes = '' } = {}) {
  const text = `${productName} ${category} ${notes}`.toLowerCase();

  if (/\b(consulting|consultancy|advisory|retainer|professional service|software service|saas|subscription|digital service|web development|design service|audit service|legal fee|training service|installation service|repair service|labour charge|labor charge|maintenance contract|service fee)\b/.test(text)) {
    return {
      kind: 'service_consulting',
      label: 'Service / Consulting Invoice',
      isService: true,
      showPhysicalDamage: false,
      showLiquidDamage: false,
      showPreviousRepair: false,
      showModifications: false,
      placeholder: 'Describe which agreed deliverable or service commitment was not completed as stated on the invoice.',
      example: 'Monthly consulting deliverable listed on the invoice was not delivered by the agreed deadline.',
      unsupportedNotice:
        'This appears to be a service or consulting invoice rather than a physical product. ClaimPilot focuses on manufacturer hardware warranties and cannot establish hardware warranty coverage for services.',
    };
  }

  if (/\b(headphone|headphones|headset|earbud|earbuds|earphone|earphones|airpods|buds|tws|neckband|soundbar|speaker|speakers|bluetooth audio|tune\s*\d+|live\s*\d+|wave\s*\d+|wh-\d+|wf-\d+|quietcomfort)\b/.test(text)) {
    return {
      kind: 'headphones_audio',
      label: 'Headphones / Audio Device',
      isService: false,
      showPhysicalDamage: true,
      showLiquidDamage: true,
      showPreviousRepair: true,
      showModifications: false,
      placeholder: 'Example: Left earbud stopped producing sound and no longer pairs via Bluetooth.',
      example: 'My Bluetooth headphones power on but produce no audio on the left side and intermittently disconnect during normal use.',
      unsupportedNotice: null,
    };
  }

  if (/\b(washing machine|washer|front load|top load|laundry|washer dryer)\b/.test(text)) {
    return {
      kind: 'washing_machine',
      label: 'Washing Machine',
      isService: false,
      showPhysicalDamage: true,
      showLiquidDamage: false,
      showPreviousRepair: true,
      showModifications: false,
      placeholder: 'Example: Machine shows error code E4, fails to drain, and the drum does not rotate during spin cycle.',
      example: 'My front-load washing machine stops mid-cycle with an error code, does not drain water, and the drum does not spin.',
      unsupportedNotice: null,
    };
  }

  if (/\b(laptop|notebook|macbook|ultrabook|thinkpad|ideapad|vivobook|zenbook|desktop|computer|pc|chromebook)\b/.test(text)) {
    return {
      kind: 'laptop_computer',
      label: 'Laptop / Computer',
      isService: false,
      showPhysicalDamage: true,
      showLiquidDamage: true,
      showPreviousRepair: true,
      showModifications: true,
      placeholder: 'Example: Laptop powers on with indicator lights, but the display stays black and battery will not charge past 40%.',
      example: 'My laptop powers on with keyboard lights, but the screen remains completely black when using the original adapter.',
      unsupportedNotice: null,
    };
  }

  if (/\b(fridge|refrigerator|air conditioner|\bac\b|split ac|microwave|oven|dishwasher|purifier|geyser|heater|mixer|grinder|iron)\b/.test(text)) {
    return {
      kind: 'appliance',
      label: 'Home Appliance',
      isService: false,
      showPhysicalDamage: true,
      showLiquidDamage: false,
      showPreviousRepair: true,
      showModifications: false,
      placeholder: 'Example: Appliance powers on normally, but the cooling compartment no longer stays cold.',
      example: 'The refrigerator interior light turns on, but the cooling compartment stopped cooling properly during normal use.',
      unsupportedNotice: null,
    };
  }

  return {
    kind: 'general',
    label: 'Product',
    isService: false,
    showPhysicalDamage: true,
    showLiquidDamage: true,
    showPreviousRepair: true,
    showModifications: true,
    placeholder: 'Example: Describe the observable symptoms, when the problem started, and any error codes shown.',
    example: 'My device stopped functioning properly during normal use, shows no visible external damage, and has not been repaired previously.',
    unsupportedNotice: null,
  };
}
