> Media update — 7 October 2026: use `assets/campaigns/moneyfriend-12x7-2026-10-07/`. All 26 images use the supplied Money Friend logo, exact 12:7 format and additional top/bottom spacing.

> Runtime update: the Real Estate Agent Partnership campaign adds two opening language versions, bringing the total to 13 campaigns and 26 language bindings. See [exact partnership template and flow](AGENT_PARTNERSHIP.md). The original 12 campaign definitions below remain unchanged.

# WhatsApp opening-template catalogue

Draft for client review - 3 October 2026. Planning only; no templates created or submitted.

## Exact count for this design

**12 unique template names, each with English and Hindi versions: 24 language-specific approval submissions.** Follow-ups are non-template replies within the customer-service window. No silent-recipient reminders or outside-window outbound follow-ups are part of this design.

## Common settings

| Field | Setting for every opening |
| --- | --- |
| Category | Marketing |
| Template type | Default |
| Languages | English (`en`) and Hindi (`hi`), two versions under the same name |
| Type of variable | Number / positional; no body placeholders are used, so no text variable samples are required |
| Media sample | Product-specific PNG specified in each record; all 26 English/Hindi images are available in the latest campaign folder |
| Header | Image; no separate text header |
| Footer, English | Reply STOP to stop promotional messages. |
| Footer, Hindi | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| All three button types | Custom (quick reply); not URL or call buttons |
| Opening trigger | Operator starts the chosen campaign, after consent, suppression, validation and template/account checks |

Default is for image/text/button introductions. Our chat workflows are backend-controlled conversations; they are not Meta WhatsApp Flows form screens. No Catalogue, Order, calling-permission or Complete flow template is required.

Customer-facing brand spelling is Money Friend, matching the supplied logo. The Personal Loan opening is the PDF sentence with that branding correction; its English buttons and four-step question sequence are retained. Hindi wording and every newly supplied branch are proposals. The source-only audit remains unchanged.

All media samples are prepared PNGs in the latest campaign folder. Use the corresponding product/language artwork at sending time. Header media is supplied in the send request even though the body has no variables.

The original logo is `assets/brand/money-friend-logo-campaign.png`. Every image should preserve it, use a clear product heading, avoid rate/approval/coverage promises, and contain no drawn WhatsApp buttons. Dedicated product images should be focused on that product. Insurance subtypes remain subject to client product confirmation.

## 1. Personal Loan

Name: `monyfriend_personal_loan_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Personal Loan campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-personal-loan-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-personal-loan-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Personal Loan | पर्सनल लोन |
| Body | Hello! Money Friend can help you explore Personal Loan options. Would you like to know more? | नमस्ते! Money Friend से पर्सनल लोन के विकल्प जानें। क्या आप अधिक जानकारी चाहेंगे? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Yes, I'm Interested | रुचि है |
| Button 2 - Custom | Check Eligibility | पात्रता की जानकारी |
| Button 3 - Custom | Talk to an Executive | टीम से बात |

Media brief: Logo + Personal Loan title + calm personal-finance illustration. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `personal.amount`. Check Eligibility starts `personal.eligibility_info`; Talk to an Executive starts `contact`.

## 2. Home Loan

Name: `monyfriend_home_loan_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Home Loan campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-home-loan-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-home-loan-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Home Loan | होम लोन |
| Body | Thinking about your own home, or transferring an existing home loan? Money Friend can help you explore your options. Shall we talk? | अपना घर खरीदने या मौजूदा होम लोन ट्रांसफर करने की सोच रहे हैं? Money Friend से विकल्प जानें। बात करें? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + Home Loan title + house and keys. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `home.purpose`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 3. Business Loan

Name: `monyfriend_business_loan_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Business Loan campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-business-loan-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-business-loan-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Business Loan | बिज़नेस लोन |
| Body | Keeping your business running or planning its next step? Explore business loan options with Money Friend. What does your business need? | बिज़नेस के रोज़मर्रा के खर्च या उसे आगे बढ़ाने के लिए फंड चाहिए? Money Friend से बिज़नेस लोन के विकल्प जानें। आपकी ज़रूरत क्या है? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + Business Loan title + small shop or business workspace. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `business.purpose`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 4. Loan Against Property

Name: `monyfriend_loan_against_property_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Loan Against Property campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-loan-against-property-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-loan-against-property-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Loan Against Property | प्रॉपर्टी पर लोन |
| Body | Have a property and a funding requirement? Explore loan against property options with Money Friend. Our team can explain how it works. | आपके पास प्रॉपर्टी है और फंड की ज़रूरत है? Money Friend से प्रॉपर्टी पर लोन के विकल्प जानें। हमारी टीम प्रक्रिया समझा सकती है। |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + Loan Against Property title + residential and commercial buildings. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `property.type`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 5. Education Loan

Name: `monyfriend_education_loan_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Education Loan campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-education-loan-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-education-loan-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Education Loan | एजुकेशन लोन |
| Body | Planning higher studies in India or abroad? Explore education loan options with Money Friend, so you can plan your next chapter. | भारत या विदेश में आगे की पढ़ाई की योजना है? Money Friend से एजुकेशन लोन के विकल्प जानें और अपने अगले कदम की तैयारी करें। |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + Education Loan title + books and graduation cap. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `education.destination`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 6. Vehicle Loan

Name: `monyfriend_vehicle_loan_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Vehicle Loan campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-vehicle-loan-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-vehicle-loan-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Vehicle Loan | वाहन लोन |
| Body | Have your next vehicle in mind? Whether new or used, explore vehicle loan options with Money Friend. Tell us what you are looking for. | अगला वाहन खरीदने की सोच रहे हैं—नया या पुराना? Money Friend से वाहन लोन के विकल्प जानें। बताइए, आप क्या तलाश रहे हैं? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + Vehicle Loan title + generic vehicle illustration. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `vehicle.condition`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 7. Life Insurance

Name: `monyfriend_life_insurance_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Life Insurance campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-life-insurance-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-life-insurance-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Life Insurance | जीवन बीमा |
| Body | Your family’s future deserves thoughtful planning. Explore life insurance options with Money Friend and understand what may suit your needs. Shall we connect? | परिवार के भविष्य की योजना सोच-समझकर बनाएं। Money Friend से जीवन बीमा के विकल्प जानें और अपनी ज़रूरत समझें। बात करें? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + Life Insurance title + reassuring family illustration. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `life.interest`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 8. Health Insurance

Name: `monyfriend_health_insurance_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Health Insurance campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-health-insurance-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-health-insurance-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Health Insurance | स्वास्थ्य बीमा |
| Body | Looking into health cover for yourself or your family? Money Friend can help explain the options, benefits and exclusions. Want to know more? | अपने या परिवार के लिए स्वास्थ्य बीमा तलाश रहे हैं? Money Friend से विकल्प, लाभ और पॉलिसी में क्या शामिल नहीं है, समझें। अधिक जानना चाहेंगे? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + Health Insurance title + individual and family illustrations. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `health.cover`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 9. General Insurance

Name: `monyfriend_general_insurance_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected General Insurance campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-general-insurance-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-general-insurance-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | General Insurance | सामान्य बीमा |
| Body | Different things need different kinds of cover. Explore general insurance options with Money Friend. Tell us what you would like to insure. | अलग-अलग ज़रूरतों के लिए अलग बीमा होता है। Money Friend से सामान्य बीमा के विकल्प जानें। बताइए, आप किसका बीमा कराना चाहते हैं? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | More details | और जानकारी |

Media brief: Logo + General Insurance title + simple protective motif; specific subtypes await client confirmation. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `general.cover`. Stop starts `stop`; More details starts `loan.details` or `insurance.details`, based on the chosen product.

## 10. All Loan Products

Name: `monyfriend_loans_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected All Loan Products campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-loans-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-loans-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | All Loan Products | सभी लोन विकल्प |
| Body | A home, an education, a business—or another goal? Explore loan options with Money Friend. Choose your need, and we will take the conversation forward. | घर, पढ़ाई, बिज़नेस या कोई और लक्ष्य? Money Friend से लोन के विकल्प जानें। अपनी ज़रूरत चुनें, फिर आगे बात करते हैं। |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | Talk to team | टीम से बात |

Media brief: Logo + all six labels: Personal Loan, Home Loan, Business Loan, Loan Against Property, Education Loan, Vehicle Loan. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `loans.select`. Stop starts `stop`; Talk to team starts `contact`, skipping qualification.

## 11. All Insurance Products

Name: `monyfriend_insurance_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected All Insurance Products campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-insurance-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-insurance-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | All Insurance Products | सभी बीमा विकल्प |
| Body | Not sure where to start with insurance? Explore life, health and general insurance with Money Friend. Our team can help explain your options. | बीमा की शुरुआत कहाँ से करें? Money Friend से जीवन, स्वास्थ्य और सामान्य बीमा के विकल्प जानें। हमारी टीम समझने में मदद कर सकती है। |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | Talk to team | टीम से बात |

Media brief: Logo + three labels: Life Insurance, Health Insurance, General Insurance. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `insurance.select`. Stop starts `stop`; Talk to team starts `contact`, skipping qualification.

## 12. Loans and Insurance

Name: `monyfriend_loans_insurance_intro_v1`. Category Marketing; type Default; variable selection Number with no body variables. Header Image; text header blank. Trigger: selected Loans and Insurance campaign launch.

| Field | English version | Hindi version |
| --- | --- | --- |
| Language | English (`en`) | Hindi (`hi`) |
| Media sample | `moneyfriend-loans-insurance-en-12x7-v3.png` (Prepared PNG) | `moneyfriend-loans-insurance-hi-12x7-v3.png` (Prepared PNG) |
| Image headline | Loans and Insurance | लोन और बीमा |
| Body | Planning your next goal or reviewing your insurance needs? Explore loan and insurance options with Money Friend. What would you like help with? | अगले लक्ष्य की तैयारी कर रहे हैं या बीमा के विकल्प देख रहे हैं? Money Friend से लोन और बीमा की जानकारी लें। किसमें मदद चाहिए? |
| Footer | Reply STOP to stop promotional messages. | प्रचार संदेश बंद करने के लिए STOP लिखें। |
| Button 1 - Custom | Interested | रुचि है |
| Button 2 - Custom | Stop | बंद करें |
| Button 3 - Custom | Talk to team | टीम से बात |

Media brief: Logo + two groups: six loan products and three insurance products; clearly separate categories. In Hindi artwork, translate the product labels and retain the exact original logo.

Interested starts `combined.select`. Stop starts `stop`; Talk to team starts `contact`, skipping qualification.

## Media readiness

Existing sample: `assets/campaigns/moneyfriend-loans-en-12x7-v3.png` (English combined loans). The other 23 product/language sample images are to be prepared. These images do not add approved template names. No image-generation work is included in this document authoring task.

## Approval and operating rules

- Follow-up text/questions/buttons are implemented as shared non-template message definitions; do not create an approved template for each branch.
- Every non-template outbound send must check that it is within 24 hours of the latest customer message. If the window expires, hold the send; this design does not use re-engagement templates.
- Every new customer response refreshes the service window. Opening-template delivery alone does not.
- Stop and typed opt-outs apply across all campaigns; the Personal Loan opening retains its PDF buttons, so its footer explains typed STOP.
- A repeat send or retry does not create a new template; reuse each approved name and exact language version for the selected recipients.
- Changing copy, adding automatic reminders or introducing outside-window updates changes the approved content scope; it is not covered by the current exact count.
- Human callback means a sales-team telephone call requested by the customer. Custom Call me captures that request; it does not initiate WhatsApp Calling.

Platform references: [WhatsApp policy](https://whatsappbusiness.com/policy/), [Meta language-version guidance](https://whatsappbusiness.com/wp-content/uploads/2026/04/Best-Practices-for-Marketing-Messages-on-WhatsApp-.pdf), [Meta template API examples](https://www.postman.com/meta/whatsapp-business-platform/folder/lczy75a/templates).
