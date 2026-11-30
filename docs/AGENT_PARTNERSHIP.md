# Real Estate Agent Partnership campaign

This is campaign 13. There are 26 opening language bindings across all campaigns: the original 24 plus English and Hindi for this campaign. Follow-ups are ordinary text/interactive messages within the 24-hour customer-service window.

## Meta template

- Category: Marketing
- Type: Default
- Name: `monyfriend_agent_partnership_intro_v1`
- Languages: English (`en`) and Hindi (`hi`), separately approved
- Variables: none (Number / positional may be selected in the Meta editor)
- Header: Image; no text header
- Buttons: Custom / Quick Reply, in the order below

### English

```text
Hi! I’m Ajinkya Bhoite from Money Friend, with 9+ years in Loan & Insurance Consulting.

Let’s support your property buyers with Home Loans, LAP, Balance Transfers and business funding, plus Life, Health & General Insurance.

Interested in partnering or need help for a client?
```

Footer: Reply STOP to stop promotional messages.

Image: `assets/campaigns/moneyfriend-12x7-2026-10-07/English/moneyfriend-partner-en-12x7-v2.png`

Buttons: Discuss Partnership / Help a Client / Request a Call

### Hindi

```text
नमस्ते! मैं Money Friend से अजिंक्य भोइटे हूँ। लोन और इंश्योरेंस कंसल्टिंग में मेरा 9+ वर्षों का अनुभव है।

आपके प्रॉपर्टी क्लाइंट्स के होम लोन, प्रॉपर्टी पर लोन, बैलेंस ट्रांसफर और बिज़नेस फंडिंग के साथ लाइफ़, हेल्थ व जनरल इंश्योरेंस में सहयोग के लिए जुड़ें।

साझेदारी पर बात करें या किसी क्लाइंट की मदद लें।
```

Footer: प्रचार संदेश बंद करने के लिए STOP लिखें।

Image: `assets/campaigns/moneyfriend-12x7-2026-10-07/Hindi/moneyfriend-partner-hi-12x7-v1.png`

Buttons: साझेदारी / क्लाइंट की मदद / कॉल का अनुरोध

English and Hindi each use dedicated partnership artwork with the supplied Money Friend branding. Both images are 1200 × 700 (12:7), with at least 56 pixels of white space above and below.

## Paths and lead records

| Opening response | Next choice | Result |
| --- | --- | --- |
| Discuss Partnership | Call Me | Partnership callback acknowledgement → human handover |
| Discuss Partnership | Chat Here | Partnership chat acknowledgement → human handover |
| Help a Client | Loan | Client assistance acknowledgement → human handover; referral category Loan |
| Help a Client | Insurance | Client assistance acknowledgement → human handover; referral category Insurance |
| Request a Call | None | Callback acknowledgement → human handover |
| STOP at any point / Stop on a follow-up | None | Campaign opt-out acknowledgement; global promotional suppression |

Each conversation has one lead with product `agent_partnership`. `agent_request` records the opening response. `partnership_contact_preference` and `referral_category` record subsequent choices where applicable. Telephone handovers have status Callback Required; chat handovers have status New Lead.

## Exact follow-up content

### `agent.partnership`

**en**

Thanks for your interest! How would you like to discuss our referral partnership?

Options: Call Me / Chat Here / Stop

Footer: Reply STOP to stop promotional messages.

**hi**

रुचि दिखाने के लिए धन्यवाद! हमारी रेफरल साझेदारी पर कैसे बात करना चाहेंगे?

Options: मुझे कॉल करें / यहीं बात करें / बंद करें

Footer: प्रचार संदेश बंद करने के लिए STOP लिखें।

### `agent.client`

**en**

Happy to help! What does your client need assistance with?

Options: Loan / Insurance / Stop

Footer: Reply STOP to stop promotional messages.

**hi**

मदद करके खुशी होगी! आपके क्लाइंट को किसमें मदद चाहिए?

Options: लोन / बीमा / बंद करें

Footer: प्रचार संदेश बंद करने के लिए STOP लिखें।

### `agent.partnership.callback.ack`

**en**

Thanks! Our team will coordinate a callback on this number to discuss the partnership.

**hi**

धन्यवाद! साझेदारी पर बात करने के लिए हमारी टीम इस नंबर पर कॉल का समय तय करेगी।

### `agent.partnership.chat.ack`

**en**

Thanks! Our team will connect with you here to discuss the partnership.

**hi**

धन्यवाद! साझेदारी पर बात करने के लिए हमारी टीम यहीं आपसे जुड़ेगी।

### `agent.client.ack`

**en**

Thanks! Our team will connect with you here to understand your client’s requirement.

**hi**

धन्यवाद! आपके क्लाइंट की ज़रूरत समझने के लिए हमारी टीम यहीं आपसे जुड़ेगी।

### `agent.callback.ack`

**en**

Thanks! Our team will coordinate a callback on this number.

**hi**

धन्यवाद! हमारी टीम इस नंबर पर कॉल का समय तय करेगी।

### `agent.stop`

**en**

You’ve been unsubscribed from promotional messages.

**hi**

आपके लिए प्रचार संदेश बंद कर दिए गए हैं।

## Operation

Refresh the dashboard. Use Flow test lab for either language. For a live campaign, sync Meta templates, upload its image in WhatsApp setup, choose a validated recipient sheet and the Real Estate Agent Partnership campaign, preview, then launch. A language is excluded until its exact template is approved, matched and recently synced, with an uploaded image ID.

No automatic reminders are scheduled. The existing one-day cooldown, opt-out, active-conversation and service-window checks apply. Existing running conversations keep their stored flow snapshots. No database schema migration is required; startup seeds the two new template bindings idempotently.
