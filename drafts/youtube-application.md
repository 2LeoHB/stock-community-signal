# 유튜브 API 심사 신청서 초안

신청 양식: https://support.google.com/youtube/contact/yt_api_form
이 저장소는 공개이므로 실명, 주소, 이메일, 프로젝트 번호, 키를 이 파일에 적지 않는다.

## 직접 채울 칸
실명, 주소, 이메일, Google Cloud **프로젝트 번호**(숫자). 회사 이름 칸에는 `self`.

## 고를 답
| 칸 | 답 |
|---|---|
| Request type | Complete a compliance audit to request for additional quota |
| Applying | As an individual user |
| Category | Analytics and Business Intelligence |
| Organization size | Independent Developer/Sole Proprietor |
| Target audience | General Public |
| Monetize | Free service |
| Ads within YouTube content | Not applicable |
| Google representative | No |
| Name contains "YouTube" | No |
| Publicly accessible | Yes |
| Use case | Analytics & Reporting |
| Google sign-in (OAuth) | No |
| Derived metrics 약관 | 읽고 동의하면 직접 체크 |
| Expected volume | Fewer than 1,000 requests per day |

API Client Name: `Stock News Mood Reader`
Primary URL: https://2leohb.github.io/stock-community-signal/
Privacy Policy URL: https://2leohb.github.io/stock-community-signal/privacy.html

## Describe your organization's work as it relates to YouTube
> I am an individual developer running a free, ad-free Korean website that shows the overall mood around ten large listed companies. It currently analyzes news headlines and summaries. I would like to add a separate section that analyzes public comments on recent YouTube videos about each company.
>
> For each company, the service finds recent public videos with search.list and reads their latest public comments with commentThreads.list. It applies a Korean investor-slang dictionary to classify each comment as positive, neutral or negative, and publishes only an aggregate per company: a 0-100 sentiment estimate, the number of comments, and the most frequent expressions.
>
> Comment text, video IDs and video titles are held in memory only during the calculation and are never stored or displayed. Author names, channel IDs and profile images are not requested from the API. No individual user or channel is scored or profiled.
>
> The section will be clearly labelled as an independent estimate that is not provided or approved by YouTube. It will be shown separately from the news score, and the two are never combined.
>
> I am requesting permission to create this derived metric (Viewer Sentiment Analysis, based on comment analysis) and to store the aggregate results. The sentiment concerns the companies discussed in the videos, not the videos' creators or channels. Please let me know if this use falls outside the policy; the feature will not be made public without approval.

## 예상 사용량
하루 4번 수집할 때 최대 search.list 40회(기본 한도 100회), commentThreads.list 320회(기본 한도 10,000 단위). 기본 한도 안이라 한도 증가는 필요 없다.
신청 이유 칸에 파생 지표만 신청하는 항목이 없어 위 답을 고른다.
Endpoints는 `youtube.search.list`, `youtube.commentThreads.list`, 총 한도는 **No change / Default quota**를 고른다. search.list의 하루 한도 칸에는 기본값 `100`을 적는다.

## 첨부할 화면 (`drafts/youtube-captures/`)
| 신청서 칸 | 파일 |
|---|---|
| Privacy Policy Screenshots | `1-privacy.png` |
| Homepage Screenshot | `2-home.png` |
| Terms of Service Documentation | `3-terms.png` |
| Conditional Evidence (Dashboard / Feature) | `4-dashboard.png` |
| Architecture Diagram | `6-architecture.png` |
| User Flow Diagrams | `7-user-flow.png` |
| Other Supporting Materials | `5-consent.png` |

칸마다 파일은 하나만 받는다. 양식 기준에 맞춰 캡처에 브라우저 주소창을 넣었다.

댓글 민심 숫자는 지어낸 예시다. 신청서에 아래 문장을 함께 적는다.

> The numbers in the comment sentiment screenshots are sample data, as marked in the dashed label ("Sample numbers, not real comments"). The feature is not public and no YouTube data has been collected yet.
