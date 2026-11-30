# Money Friend: source-only customer flow and WhatsApp template audit

Date: 3 October 2026. Planning analysis only; no application code, campaigns or Meta submissions.

## Source and method

Source: `/Users/siddheshdeshmukh/Downloads/Teams -  MoneyFriend_WhatsApp_Lead_Generation (1).pdf`, all 12 pages, reviewed as extracted text and rendered page images. PDF page numbers below are physical page numbers.

Customer content comes exclusively from this PDF. Earlier chat drafts, the existing campaign-flow design and the logo PDF are not used to fill gaps. Meta's official documentation is used only to classify message types and approval requirements. Template/internal message names below are proposed identifiers, not names supplied by the PDF. Original wording is retained, with layout whitespace normalized.

## Main finding

The PDF specifies 12 campaign concepts, but provides customer-facing content for only one example: Personal Loan on page 3. That example has one fully worded English opening and four subsequent question labels with their options. It is not a complete branching script: the Check Eligibility branch, detailed executive-contact steps, acknowledgements and exception handling are missing. The other 11 campaigns have no opening copy or question/option scripts. No Hindi customer copy is provided anywhere.

Consequently, a fully populated, source-exact template set and final deduplicated approval count cannot be determined from this document. The earlier 12-template/24-language-version answer is a planning estimate, not an audited inventory of distinct supplied messages.

## Page coverage

| Pages | Content reviewed | Effect on customer-flow analysis |
| --- | --- | --- |
| 1 | Executive summary, 12 campaigns, English/Hindi, predefined button-based system | Scope, not additional customer messages |
| 2 | Six loans, three insurance products, three combined campaigns; initial campaign journey | Establishes 12 concepts |
| 3 | Overall journey and Personal Loan example | Only explicit opening and question/option sequence |
| 4 | Twelve Dedicated Campaign Templates; dashboard and lead states | Campaign catalogue, not 12 scripts |
| 5 | Reporting, Excel fields and validation, sending volume | No additional customer message content |
| 6 | Approved-template usage, service window, escalation and opt-out requirements | Cross-flow requirements with missing customer copy |
| 7 | Policy, security and languages | Later interaction follows captured language preference |
| 8 | Human handover and ten-step operator workflow | Defines business endpoint, not handover message text |
| 9 | Timeline, Meta charges, scope begins | Content and approvals remain dependencies |
| 10 | Included/excluded scope | Eligibility engine excluded; financial product content creation excluded |
| 11 | Client responsibilities and terms | Client to supply promotional and English/Hindi content and approval |
| 12 | Backup, confidentiality, support and benefits | No additional customer message content |

## Shared journey actually specified

Pages 2-3: Customer data in Excel -> Campaign selection -> Approved WhatsApp template -> Customer receives message -> Customer selects button -> Button-based chatbot flow -> Requirement and product selection -> Lead information collection -> Lead generated -> Human sales team handover -> Sales follow-up.

Page 8, Human Team Handover: Customer selects Interested -> Selects product -> Provides basic requirement -> Lead created -> Human sales executive -> Calls or chats with the customer -> Sales process.

These are business stages. They do not supply literal WhatsApp messages, product-selection options or one message per stage. Page 8's shorthand Interested is not another exact opening button replacing page 3's Yes, I'm Interested.

The operator workflow on page 8 is: upload Excel -> select campaign and template -> select language -> review campaign -> start -> recipients receive approved template -> button interaction -> response capture -> qualified lead -> human handover. Operator actions are not additional customer templates.

## Flow-by-flow register and proposed opening-template names

The order and campaign labels below follow page 4. Page 2 lists the same concepts in a different order. Insurance, general is the combined insurance campaign; General Insurance is the distinct insurance product. They must not be merged just because their names look similar.

| # | Exact campaign label, page 4 | Proposed opening name | Exact opening / buttons / follow-ups | Known number of follow-up messages |
| --- | --- | --- | --- | --- |
| 1 | Insurance, general | `money_friend_insurance_general_intro_v1` | Not supplied. Page 2 identifies Insurance Products, combined; shared journey only. | Unknown |
| 2 | Loan, general | `money_friend_loan_general_intro_v1` | Not supplied. Page 2 identifies Loan Products, combined; shared journey only. | Unknown |
| 3 | Loan and Insurance | `money_friend_loan_and_insurance_intro_v1` | Not supplied. Combined campaign; shared journey only. | Unknown |
| 4 | Personal Loan | `money_friend_personal_loan_intro_v1` | Opening M0 and three buttons supplied. Interested branch M1 -> M2 -> M3 -> M4 -> sales handover. Other branch details incomplete. | Four specified on Interested branch; other branches unknown |
| 5 | Home Loan | `money_friend_home_loan_intro_v1` | Not supplied; shared journey only. | Unknown |
| 6 | Business Loan | `money_friend_business_loan_intro_v1` | Not supplied; shared journey only. | Unknown |
| 7 | Loan Against Property | `money_friend_loan_against_property_intro_v1` | Not supplied; shared journey only. | Unknown |
| 8 | Education Loan | `money_friend_education_loan_intro_v1` | Not supplied; shared journey only. | Unknown |
| 9 | Vehicle Loan | `money_friend_vehicle_loan_intro_v1` | Not supplied; shared journey only. | Unknown |
| 10 | Life Insurance | `money_friend_life_insurance_intro_v1` | Not supplied; shared journey only. | Unknown |
| 11 | Health Insurance | `money_friend_health_insurance_intro_v1` | Not supplied; shared journey only. | Unknown |
| 12 | General Insurance | `money_friend_general_insurance_intro_v1` | Not supplied; shared journey only. | Unknown |

For each row, the opening's trigger would be launch of its selected campaign under the campaign workflow. Only row 4 has exact content. The other proposed names are content slots, not verified distinct templates and not submission-ready messages. English and Hindi are required for the project, but no Hindi script can be reproduced from the source.

## Consolidated unique message content actually present

### M0: Personal Loan opening

Proposed approved-template name: `money_friend_personal_loan_intro_v1`.

Exact English body:

> Hello! Money Friend can help you explore Personal Loan options. Would you like to know more?

Exact buttons, in order:

1. Yes, I'm Interested
2. Check Eligibility
3. Talk to an Executive

Trigger: selected Personal Loan campaign is launched and the recipient receives the opening. Classification: approved Marketing template for this promotional business-initiated opening. The PDF's printed leading `>` is quotation formatting, not proposed message content.

Header/image/footer, variables and Hindi version: not specified. Do not insert the earlier image design, Stop button or revised brand spelling into this source-exact opening.

### M1-M4: four unique follow-up definitions

The Question column below reproduces table labels from the PDF. The PDF does not supply fuller conversational sentences. Using these labels directly as message bodies preserves the source, but does not make them client-approved final copy.

| ID | Proposed internal message name | Exact question label | Exact options in order | Trigger | Progression |
| --- | --- | --- | --- | --- | --- |
| M1 | `personal_loan_amount_required` | Loan amount required | ₹1 to 5 Lakh; ₹5 to 10 Lakh; ₹10 to 20 Lakh; Above ₹20 Lakh | M0: Yes, I'm Interested | Any listed amount -> M2 |
| M2 | `personal_loan_employment_type` | Employment type | Salaried; Self Employed; Business Owner | Any M1 amount | Any listed employment type -> M3 |
| M3 | `preferred_language` | Preferred language | English; Hindi | Any M2 employment type | Either listed language -> M4; page 7 says subsequent interaction uses captured preference |
| M4 | `enquiry_next_step` | Next step | Request a Call; Submit Enquiry; Talk to Executive | Either M3 language | Any listed action -> overall enquiry transfer to sales team; exact branch-specific messages absent |

M1-M4 can be non-template interactive replies when sent within 24 hours of the latest customer message. Each is counted once regardless of the number of responses reaching it. These are four internal message definitions, not four required Meta-approved templates under that condition.

### Every named response and branch

| At | Exact customer response | Documented next step / limit of evidence |
| --- | --- | --- |
| M0 | Yes, I'm Interested | M1 |
| M0 | Check Eligibility | No follow-up, eligibility questions, result or destination supplied |
| M0 | Talk to an Executive | Executive escalation is intended by this label and page 6; no exact response or branch sequence supplied |
| M1 | ₹1 to 5 Lakh | M2; amount captured |
| M1 | ₹5 to 10 Lakh | M2; amount captured |
| M1 | ₹10 to 20 Lakh | M2; amount captured |
| M1 | Above ₹20 Lakh | M2; amount captured |
| M2 | Salaried | M3; employment captured |
| M2 | Self Employed | M3; employment captured |
| M2 | Business Owner | M3; employment captured |
| M3 | English | M4; English selected for subsequent interaction |
| M3 | Hindi | M4; Hindi selected for subsequent interaction, but exact Hindi text absent |
| M4 | Request a Call | Overall enquiry handover applies; callback timing, scheduling and confirmation not specified |
| M4 | Submit Enquiry | Overall enquiry handover applies; no extra form, questions or acknowledgement specified |
| M4 | Talk to Executive | Overall enquiry handover applies; connection/assignment acknowledgement not specified |
| Any stage | No response, typed text, unlisted answer or opt-out request | No exact response script or branch specified. Opt-out suppression is required on pages 6-7, but its customer-facing interaction is absent |

The PDF does not assign different follow-up messages to the four amount choices, three employment choices or two language choices, beyond the language change. They converge on the next listed question.

There are 4 x 3 x 2 x 3 = 72 possible combinations of the listed choices along the Interested branch. This is a mathematical expansion of the sequential table, not 72 messages or 72 templates. On that specified branch, the system sends one opening and four follow-up prompts before the stated business handover. Any additional confirmation is undefined and not counted. Neither the Check Eligibility branch nor the executive branch can be assigned an exact message count.

The original label Talk to an Executive at M0 and Talk to Executive at M4 differs. Both are retained exactly; the audit does not silently standardize them.

## Reuse and deduplication

Confirmed reuse inside Personal Loan:

- M2 is the same definition after any of the four amount choices.
- M3 is the same definition after any of the three employment choices.
- M4 is one conceptual next-step definition with the required language variant after either language choice. Only its English labels are supplied.
- Human handover is a shared business endpoint, not a separately supplied message.

Cross-flow customer-message reuse cannot be confirmed: other campaign scripts are missing. Preferred language and Next step are candidates for sharing if later scripts use identical text/options, but this is a possible future design choice, not evidence of existing duplicate messages. Do not copy Personal Loan amount or employment questions into Home Loan or insurance campaigns without approval.

The PDF never supplies a generic opening with a product-name variable. A future parameterized template might serve multiple campaigns if correctly approved for its purpose, but cannot be counted as source-defined reuse. Twelve campaigns do not automatically prove twelve unique Meta template bodies.

## WhatsApp format and specification gaps

1. M1 lists four options. A regular interactive reply-button message supports up to three replies. To retain all four option labels, an interactive list is a possible implementation format; its menu-opening button label is not supplied by the PDF. It is not necessary to create four approved templates or silently remove an amount option.
2. Page 6 promises Talk to Executive at each stage. Page 3 does not include it in the amount, employment or preferred-language rows. The exact placement and presentation are unresolved. Adding it would change the source-specified option sets, and could push three-choice prompts beyond the regular reply-button limit.
3. Check Eligibility has no branch specification. Page 8 says the bot does not assess eligibility; page 10 excludes a loan eligibility engine. The PDF does not resolve what this button should do. This audit does not invent an eligibility engine or a sales-routing branch.
4. Opt-out is required, but no Stop button, opt-out keyword, instructions or acknowledgement is supplied. The earlier chat's Stop design is outside this audit.
5. Hindi support and approvals are required on pages 7-8 and 11, but no Hindi body, question or button translations are supplied.
6. No customer product-selection menus are supplied for any combined campaign. The list of product categories is not itself an exact menu script.
7. No callback scheduling, enquiry form or closing/assignment messages are supplied. Sales-team calls/chats are the intended business endpoint, not a supplied automated script.
8. No timeout, no-response reminder, re-engagement message or response to typed/unexpected input is supplied. No such extra templates are counted.
9. No image-header specification, image attachment, footer or template variables are included in the customer example. Branding is a client input, not a supplied media-message definition.
10. Lead status names on page 4 are dashboard states, not additional messages to customers. Sales follow-up on page 3 is not a scripted approved-template definition.

## Approval count and assumptions

Meta requires approved templates for business-initiated openings and for sends outside the service window. Non-template replies are allowed within 24 hours of the latest customer message; the window resets on each new customer message. An opening send alone does not open it. Approval is based on message content, purpose and language, not on how many backend branches or button combinations exist.

| Counting question | Result justified by this PDF |
| --- | --- |
| Campaign concepts | 12 |
| Fully written distinct customer opening bodies | 1, English Personal Loan example |
| Additional unique question/option definitions | 4, with question labels rather than full conversational copy |
| Total supplied message definitions | 5: M0-M4; only M0 has a complete sentence body |
| Supplied openings requiring approval if used for campaign initiation | 1 English Marketing-template candidate; not a claim it is already approved or ready without content review |
| Mandatory approved templates for the four follow-ups, if timely in-window replies | 0 |
| Cross-campaign duplicate messages proven by supplied scripts | None established |
| Hindi customer-message content supplied | None |
| Final unique approved-template count for all 12 flows | Not determinable from the supplied content |
| Conditional full-scope estimate | 12 distinct opening template names x 2 language versions = 24 language-specific approvals |

The conditional 12/24 estimate assumes: (a) every campaign has one distinct opening rather than sharing an approved generic/parameterized opening; (b) every opening is prepared in English and Hindi; (c) follow-up prompts are sent as timely replies within the service window; and (d) no outside-window reminder, re-engagement, automated callback update or human WhatsApp follow-up is included. These content and timing assumptions are not fully established by the PDF. Additional outside-window messages could increase the requirement; future verified reuse could reduce the number of unique opening names.

Meta allows language variants under the same template name. Thus 12 names with English and Hindi variants means 24 language-version submissions/approvals, not necessarily 24 different names. Switching M4 to Hindi requires the Hindi follow-up content, but not separate Meta approval when M4 is an in-window non-template reply.

## External sources used only for platform classification

- [WhatsApp Business Messaging Policy](https://whatsappbusiness.com/policy/): approved initiation, 24-hour replies, human escalation and opt-out requirements.
- [Meta-hosted interactive message API reference](https://whatsapp.github.io/WhatsApp-Nodejs-SDK/api-reference/messages/interactive/): reply-button versus list-message structure and up to three reply buttons. The SDK is archived; it is cited for its documented message format, not recommended as the implementation SDK.
- [Meta marketing-message best practices, template-review guidance](https://whatsappbusiness.com/wp-content/uploads/2026/04/Best-Practices-for-Marketing-Messages-on-WhatsApp-.pdf): add languages to a template in Business Manager, or submit the same name with a different language through the API.

Customer-flow evidence remains exclusively the supplied project PDF. The audit does not amend the existing implementation or campaign-flow design.
