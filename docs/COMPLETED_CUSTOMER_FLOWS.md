> Runtime update: the Real Estate Agent Partnership campaign adds two opening language versions, bringing the total to 13 campaigns and 26 language bindings. See [exact partnership template and flow](AGENT_PARTNERSHIP.md). The original 12 campaign definitions below remain unchanged.

# Completed customer interaction flows

Draft for client review - 3 October 2026. Planning only. New content fills the PDF gaps; this document is not an exact transcription of the source.

## Scope and exact approval count

The 12 campaign openings are defined in WHATSAPP_TEMPLATE_CATALOGUE.md and its 24-row CSV. Each opening has English and Hindi versions. **12 approved template names / 24 language-specific approval versions.** All later messages below are non-template replies sent within 24 hours of the latest customer message. No reminders, re-engagement or unsolicited outside-window follow-ups are included.

There are **24 unique automated follow-up message definitions**, each with English and Hindi text: 48 internal language versions. This internal inventory adds **zero mandatory Meta-approved templates** under the service-window rule. Template name count, internal message-definition count and customer path length are different quantities.

## Preserved and proposed content

Preserved from the PDF: Personal Loan amount, employment, preferred-language and final-action sequence, including original English question labels/options; original English opening button labels. Personal opening branding uses Money Friend to match the latest supplied logo. Personal Hindi translations, the eligibility-information branch, closing acknowledgements and all other product flows are proposed.

The Personal Loan opening retains its PDF buttons rather than the earlier Interested / Stop convention. Every opening footer supports typed STOP. Every active follow-up supports typed STOP and TEAM, so executive escalation does not require adding a fourth reply button to the PDF employment or final-action prompts. Other product prompts retain a visible Stop choice.

General insurance Vehicle/Home/Travel/Business cover and life insurance Other life plans are proposed categories, not claims that the client offers every subtype. Confirm them before campaign launch. If a subtype is unavailable, update the relevant interactive menu; the general opening template remains unchanged.

## Common behaviour

- Opening image only. No repeated image in qualification, details, contact or acknowledgement messages.
- Opening sends only after consent, suppression and campaign validation checks. No reply means no subsequent automated message.
- Personal Check Eligibility offers information and a human discussion; it does not calculate or promise eligibility.
- Any question captures the selected value, then continues independently for that customer. Keep source campaign and selected product separately.
- A combined campaign routes into the selected product question, reusing it; it does not send that product’s opening template again.
- Language follows the opening version until changed. Personal preferred-language selection changes the next message; at other steps a recognised request for English/Hindi changes the language and reissues the pending prompt.
- Typed STOP, stop/opt-out equivalents and the Stop button override all flow actions. Suppression survives re-upload and applies across all 12 campaigns. Typed TEAM or recognised executive requests lead to contact preference.
- Recognise only clear known choices. Unclear input gets help once; if still unclear, enqueue human chat with context and use chat.ack after successful storage. Do not guess financial answers.
- Before every non-template send, verify the customer-service window. If it has expired, hold the send and mark human attention; do not automatically send another opening. Customer reply permits continuation.
- Acknowledgements describe completed storage/assignment, so send them only after those actions succeed. Handover pauses automated prompts. Human WhatsApp messages also follow the service-window rule.
- Call me/Request a Call is a telephone callback request, not WhatsApp Calling. No call is promised at a fixed time.
- No PAN, Aadhaar, bank account details, salary slips, health history or eligibility result are collected by these bot prompts.

Active follow-up footer (English): Reply STOP to stop or TEAM for our team.

Active follow-up footer (Hindi): बंद करने के लिए STOP, टीम से बात के लिए TEAM लिखें।

Terminal text acknowledgements have no buttons or footer.

## All 12 complete paths

| Campaign | Opening choices and route | Main path after interest | Extra qualification prompts beyond product selection |
| --- | --- | --- | --- |
| Personal Loan | Yes, I'm Interested -> personal.amount; Check Eligibility -> personal.eligibility_info; Talk to an Executive -> contact | amount -> employment -> language -> next action -> appropriate acknowledgement and handover | 4, plus terminal acknowledgement |
| Home Loan | Interested -> home.purpose; More details -> loan.details; Stop -> stop | Buy a home / Transfer loan -> contact -> callback.ack or chat.ack | 1 |
| Business Loan | Interested -> business.purpose; More details -> loan.details; Stop -> stop | Working capital / Business growth -> contact -> callback.ack or chat.ack | 1 |
| Loan Against Property | Interested -> property.type; More details -> loan.details; Stop -> stop | Residential / Commercial -> contact -> callback.ack or chat.ack | 1 |
| Education Loan | Interested -> education.destination; More details -> loan.details; Stop -> stop | India / Abroad -> contact -> callback.ack or chat.ack | 1 |
| Vehicle Loan | Interested -> vehicle.condition; More details -> loan.details; Stop -> stop | New vehicle / Used vehicle -> contact -> callback.ack or chat.ack | 1 |
| Life Insurance | Interested -> life.interest; More details -> insurance.details; Stop -> stop | Term cover / Other life plans -> contact -> callback.ack or chat.ack | 1 |
| Health Insurance | Interested -> health.cover; More details -> insurance.details; Stop -> stop | Individual / Family -> contact -> callback.ack or chat.ack | 1 |
| General Insurance | Interested -> general.cover; More details -> insurance.details; Stop -> stop | Choose one cover -> contact -> callback.ack or chat.ack | 1 list prompt |
| All Loan Products | Interested -> loans.select; Talk to team -> contact; Stop -> stop | Choose one of six loans -> reuse its product path | 1 selection + selected product path |
| All Insurance Products | Interested -> insurance.select; Talk to team -> contact; Stop -> stop | Choose Life/Health/General -> reuse its product path | 1 selection + selected product path |
| Loans and Insurance | Interested -> combined.select; Talk to team -> contact; Stop -> stop | Loans / Insurance -> corresponding product list -> reuse product path | 2 selections + selected product path |

All follow-up node bodies, menu-opening labels and option-to-next-message mappings appear below. The template catalogue gives each opening’s exact body, footer and buttons.

## 1. personal.amount

Format: List. Meta-approved template required: **No, within the service window**.

English: Loan amount required

Hindi: कितनी लोन राशि चाहिए?

List-opening button: `Select amount` / `राशि चुनें` (new proposed UI text).

| English option | Hindi option | Next node |
| --- | --- | --- |
| ₹1 to 5 Lakh | ₹1 से 5 लाख | `personal.employment` |
| ₹5 to 10 Lakh | ₹5 से 10 लाख | `personal.employment` |
| ₹10 to 20 Lakh | ₹10 से 20 लाख | `personal.employment` |
| Above ₹20 Lakh | ₹20 लाख से अधिक | `personal.employment` |

Ranges are retained as written in the PDF; endpoint boundaries are not independently interpreted. Store the chosen bucket label.

## 2. personal.employment

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Employment type

Hindi: आपका रोजगार प्रकार क्या है?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Salaried | नौकरी | `personal.language` |
| Self Employed | स्वरोज़गार | `personal.language` |
| Business Owner | बिज़नेस मालिक | `personal.language` |

## 3. personal.language

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Preferred language

Hindi: किस भाषा में बात करना चाहेंगे?

| English option | Hindi option | Next node |
| --- | --- | --- |
| English | English | `personal.next` |
| Hindi | हिंदी | `personal.next` |

Choosing English/Hindi updates the preferred language before sending personal.next.

## 4. personal.next

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Next step

Hindi: आगे कैसे बढ़ना चाहेंगे?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Request a Call | कॉल का अनुरोध | `callback.ack` |
| Submit Enquiry | पूछताछ भेजें | `enquiry.ack` |
| Talk to Executive | टीम से बात | `chat.ack` |

## 5. home.purpose

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: What do you need the home loan for?

Hindi: होम लोन किसलिए चाहिए?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Buy a home | घर खरीदना | `contact` |
| Transfer loan | लोन ट्रांसफर | `contact` |
| Stop | बंद करें | `stop` |

## 6. business.purpose

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: What would the loan support?

Hindi: लोन किस काम के लिए चाहिए?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Working capital | कार्यशील पूंजी | `contact` |
| Business growth | बिज़नेस बढ़ाना | `contact` |
| Stop | बंद करें | `stop` |

## 7. property.type

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Which property type would you like to discuss?

Hindi: किस तरह की प्रॉपर्टी पर बात करना चाहेंगे?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Residential | रिहायशी | `contact` |
| Commercial | व्यावसायिक | `contact` |
| Stop | बंद करें | `stop` |

## 8. education.destination

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Where do you plan to study?

Hindi: कहाँ पढ़ाई करने की योजना है?

| English option | Hindi option | Next node |
| --- | --- | --- |
| India | भारत | `contact` |
| Abroad | विदेश | `contact` |
| Stop | बंद करें | `stop` |

## 9. vehicle.condition

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Is the vehicle new or used?

Hindi: वाहन नया है या पुराना?

| English option | Hindi option | Next node |
| --- | --- | --- |
| New vehicle | नया वाहन | `contact` |
| Used vehicle | पुराना वाहन | `contact` |
| Stop | बंद करें | `stop` |

## 10. life.interest

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: What would you like to explore?

Hindi: किस बारे में जानकारी चाहिए?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Term cover | टर्म बीमा | `contact` |
| Other life plans | अन्य जीवन बीमा | `contact` |
| Stop | बंद करें | `stop` |

## 11. health.cover

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Who needs the cover?

Hindi: बीमा किसके लिए चाहिए?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Individual | एक व्यक्ति | `contact` |
| Family | परिवार | `contact` |
| Stop | बंद करें | `stop` |

## 12. general.cover

Format: List. Meta-approved template required: **No, within the service window**.

English: Which insurance would you like to discuss?

Hindi: किस बीमा पर बात करना चाहेंगे?

List-opening button: `Select cover` / `बीमा चुनें` (new proposed UI text).

| English option | Hindi option | Next node |
| --- | --- | --- |
| Vehicle cover | वाहन बीमा | `contact` |
| Home cover | घर का बीमा | `contact` |
| Travel cover | यात्रा बीमा | `contact` |
| Business cover | बिज़नेस बीमा | `contact` |
| Stop | बंद करें | `stop` |

## 13. loans.select

Format: List. Meta-approved template required: **No, within the service window**.

English: Which loan would you like to discuss?

Hindi: किस लोन पर बात करना चाहेंगे?

List-opening button: `Select loan` / `लोन चुनें` (new proposed UI text).

| English option | Hindi option | Next node |
| --- | --- | --- |
| Personal Loan | पर्सनल लोन | `personal.amount` |
| Home Loan | होम लोन | `home.purpose` |
| Business Loan | बिज़नेस लोन | `business.purpose` |
| Loan Against Property | प्रॉपर्टी पर लोन | `property.type` |
| Education Loan | एजुकेशन लोन | `education.destination` |
| Vehicle Loan | वाहन लोन | `vehicle.condition` |
| Stop | बंद करें | `stop` |

## 14. insurance.select

Format: List. Meta-approved template required: **No, within the service window**.

English: Which insurance would you like to discuss?

Hindi: किस बीमा पर बात करना चाहेंगे?

List-opening button: `Select insurance` / `बीमा चुनें` (new proposed UI text).

| English option | Hindi option | Next node |
| --- | --- | --- |
| Life Insurance | जीवन बीमा | `life.interest` |
| Health Insurance | स्वास्थ्य बीमा | `health.cover` |
| General Insurance | सामान्य बीमा | `general.cover` |
| Stop | बंद करें | `stop` |

## 15. combined.select

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: What would you like help with?

Hindi: आपको किस बारे में मदद चाहिए?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Loans | लोन | `loans.select` |
| Insurance | बीमा | `insurance.select` |
| Stop | बंद करें | `stop` |

## 16. personal.eligibility_info

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Eligibility depends on the lender’s assessment. Would you like to discuss your requirement?

Hindi: पात्रता ऋणदाता की जाँच पर निर्भर है। अपनी ज़रूरत पर बात करना चाहेंगे?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Continue | आगे बढ़ें | `personal.amount` |
| Talk to team | टीम से बात | `contact` |
| Stop | बंद करें | `stop` |

## 17. loan.details

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Our team can discuss your requirement and available loan options. Terms depend on the lender’s assessment.

Hindi: हमारी टीम आपकी ज़रूरत और लोन विकल्पों पर बात कर सकती है। शर्तें ऋणदाता की जाँच पर निर्भर हैं।

| English option | Hindi option | Next node |
| --- | --- | --- |
| Interested | रुचि है | `$product_start` |
| Talk to team | टीम से बात | `contact` |
| Stop | बंद करें | `stop` |

`$product_start` is the entry question for the already selected product. No new opening template is sent.

## 18. insurance.details

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Our team can explain insurance options. Cover, premiums and exclusions depend on the insurer and policy.

Hindi: हमारी टीम बीमा विकल्प समझा सकती है। कवर, प्रीमियम और सीमाएँ बीमा कंपनी और पॉलिसी पर निर्भर हैं।

| English option | Hindi option | Next node |
| --- | --- | --- |
| Interested | रुचि है | `$product_start` |
| Talk to team | टीम से बात | `contact` |
| Stop | बंद करें | `stop` |

`$product_start` is the entry question for the already selected product. No new opening template is sent.

## 19. contact

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: How would you like our team to help?

Hindi: हमारी टीम कैसे मदद करे?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Call me | मुझे कॉल करें | `callback.ack` |
| Chat here | यहीं बात करें | `chat.ack` |
| Stop | बंद करें | `stop` |

## 20. callback.ack

Format: Text. Meta-approved template required: **No, within the service window**.

English: Thanks. Your callback request is with our team. We will confirm the time.

Hindi: धन्यवाद। आपकी कॉल की रिक्वेस्ट टीम को मिल गई है। टीम समय की पुष्टि करेगी।

No buttons. Terminal action: Persist lead, explicit telephone callback request and queue assignment before acknowledgement; pause bot.

## 21. chat.ack

Format: Text. Meta-approved template required: **No, within the service window**.

English: Thanks. Your enquiry is with our team. You can share your question here.

Hindi: धन्यवाद। आपकी पूछताछ टीम को मिल गई है। आप अपना सवाल यहीं लिख सकते हैं।

No buttons. Terminal action: Persist lead and queue assignment before acknowledgement; pause bot; forward later customer messages to team.

## 22. enquiry.ack

Format: Text. Meta-approved template required: **No, within the service window**.

English: Thanks. Your enquiry has been recorded and sent to our team.

Hindi: धन्यवाद। आपकी पूछताछ दर्ज करके हमारी टीम को भेज दी गई है।

No buttons. Terminal action: Persist enquiry and queue assignment before acknowledgement; pause bot.

## 23. stop

Format: Text. Meta-approved template required: **No, within the service window**.

English: Done. Promotional WhatsApp messages from Money Friend are stopped.

Hindi: ठीक है। Money Friend के प्रचार वाले WhatsApp संदेश बंद कर दिए गए हैं।

No buttons. Terminal action: Persist global marketing suppression, cancel queued promotional sends and pending automated prompts, alert assigned team; acknowledge once.

## 24. help

Format: Reply buttons. Meta-approved template required: **No, within the service window**.

English: Would you like to continue or speak to our team?

Hindi: आगे बढ़ना चाहेंगे या टीम से बात करना चाहेंगे?

| English option | Hindi option | Next node |
| --- | --- | --- |
| Continue | आगे बढ़ें | `$resume` |
| Talk to team | टीम से बात | `contact` |
| Stop | बंद करें | `stop` |

`$resume` is the last pending question; after a second unclear response route to human chat.

## Deduplication

- Six loan campaigns share loan.details where their opening offers More details; insurance campaigns share insurance.details. Personal Loan uses its distinct eligibility-information branch.
- All campaigns reuse contact, callback.ack, chat.ack, stop and help where applicable. Personal Loan additionally uses enquiry.ack.
- Combined campaign selections reuse the same product-entry prompts as dedicated campaigns. They do not duplicate product-opening templates.
- Repeating a prompt or receiving different answers does not create another message definition.

## Source boundary

The source-only PDF audit is docs/PDF_FLOW_AUDIT.md. This completed draft intentionally adds the missing customer copy, branches and exception behaviour under the user’s latest instruction. It does not alter that audit or implement the application.
