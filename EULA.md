# End User License Agreement (EULA): AI Match Analyst

**DRAFT for review by the legal team. Not legal advice. Items in [square brackets] must be completed by legal.**

Version 0.1, December 2026.

## 1. Parties and acceptance
This agreement is between [Licensor name and address] ("we") and the person or organisation that installs or
uses the AI Match Analyst application ("you"). By installing or using the application you accept these terms.
If you do not accept them, do not use the application.

## 2. What the application does
AI Match Analyst produces tactical reports about past football matches. Statistics and expected-goals (xG) values
are computed by code from a public event dataset. A language model then writes a draft text that explains these
numbers. A person must review and approve the draft before it can be exported.

## 3. Licence grant
We grant you a non-exclusive, non-transferable, revocable licence to install and use the application for
internal analysis of football matches. You may not resell, sublicense or offer the application as a hosted
service to third parties without our written permission. [Confirm scope with legal; the source code itself may
be published under a separate open-source licence.]

## 4. Data
- **Match data.** The application uses the Wyscout soccer match event dataset published by Pappalardo et al.
  (figshare, collection 4415000, version 5) under the Creative Commons Attribution 4.0 licence (CC BY 4.0).
  Any report or output you share must keep the attribution to that dataset and its authors.
- **Coverage.** The data covers seven competitions from 2016 to 2018. It contains no possession figure, and
  penalties and own goals are not part of the shot and xG data. Outputs are limited to what the data contains.
- **Player data.** The dataset contains player names and match events, which are public sporting
  information. You must not use the application to profile private aspects of any person's life.

## 5. Privacy
- The application does not require an account and does not collect personal data about you.
- **Local mode (default):** the questions you type and the reports generated never leave the machine that runs
  the application.
- **Cloud mode (optional, `LLM_PROVIDER=groq`):** the match facts and the question you type are sent to Groq,
  Inc. for processing, under Groq's own terms and privacy policy. Do not type personal or confidential
  information into questions. The operator who enables cloud mode is responsible for informing users.
- Server logs record technical errors with a reference code. They do not store the text of questions or
  reports. [Confirm log retention period with legal.]

## 6. AI models
- **Language model:** Qwen3-4B-Instruct-2507 by the Qwen Team (Alibaba), licensed under Apache 2.0, used
  without changes in a 4-bit quantised file whose SHA-256 hash is pinned.
- **xG model:** a logistic regression trained by us on the dataset above. It estimates the probability that a
  shot becomes a goal from shot distance and angle only.
- Third-party components keep their own licences (llama.cpp: MIT; Streamlit: Apache 2.0; nginx: BSD-2-Clause;
  Python libraries: see `requirements.txt`). [Legal to attach the full third-party notices.]

## 7. Errors, human review and acceptable use
- Generated text **can be wrong** even when every number in it is correct, for example by attaching a number
  to the wrong label or drawing a conclusion the data does not support. An automatic check flags numbers and
  player names that are not in the computed facts, but it cannot catch every error.
- **Every report must be reviewed by a person before it is exported or shared.** The application enforces
  this: export is only possible after the grounding check passes and a named reviewer approves.
- You must not use the application or its outputs for betting or gambling, to predict match results, or as the
  sole basis for decisions about a person's employment, contract, transfer or health.

## 8. No warranty
The application is provided "as is", without warranties of any kind, including accuracy, fitness for a
particular purpose and non-infringement. Match statistics and model outputs are estimates.

## 9. Limitation of liability
To the maximum extent permitted by law, we are not liable for any indirect, incidental or consequential damage,
or for decisions made on the basis of the application's outputs. [Legal to set the liability cap.]

## 10. Security
You are responsible for running the application in a secure environment, keeping API keys in environment
variables and never in shared files, and applying updates we publish.

## 11. Termination
This licence ends automatically if you break these terms. On termination you must stop using the application and
delete your copies.

## 12. Changes and governing law
We may update this agreement and will publish the new version with the application. This agreement is governed
by the laws of [jurisdiction], and disputes are subject to the courts of [venue].

## 13. Contact
[Contact email for questions about this agreement.]
