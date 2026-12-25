
### **Chiều A — Đối tượng được kiểm tra**

Kế thừa các nhóm về tài nguyên, thuộc tính và quan hệ phụ thuộc trong mục 2.3 của bài báo IaC-Eval.

proceedings.neurips.cc

| ID | Category             | Điều kiện gán nhãn                              |
| -- | -------------------- | ---------------------------------------------------- |
| T1 | Resource existence   | Kiểm tra tài nguyên có tồn tại không          |
| T2 | Attribute            | Kiểm tra sự tồn tại hoặc giá trị thuộc tính |
| T3 | Resource cardinality | Kiểm tra số lượng tài nguyên                   |
| T4 | Relationship         | Kiểm tra liên kết giữa các tài nguyên         |
| T0 | Other/Unclear        | Chưa thể phân loại                               |

Với thuộc tính, ghi thêm yêu cầu đó là bắt buộc, tùy chọn hay chưa rõ dựa trên đề bài và căn cứ liên quan.


### **Chiều B — Cơ chế kiểm tra**

Đây là nhóm đề xuất ban đầu, sẽ được kiểm chứng và bổ sung từ dataset.

| ID | Category              | Điều kiện gán nhãn                                     |
| -- | --------------------- | ----------------------------------------------------------- |
| M1 | Presence check        | Kiểm tra sự tồn tại của dữ liệu                      |
| M2 | Value comparison      | So sánh bằng, khác hoặc khoảng giá trị               |
| M3 | String matching       | So khớp chuỗi con, biểu thức chuỗi                     |
| M4 | Structured data check | Kiểm tra các trường bên trong dữ liệu có cấu trúc |
| M5 | Reference checking    | Kiểm tra tham chiếu hoặc đối chiếu giữa tài nguyên |
| M6 | Aggregation           | Đếm hoặc tổng hợp nhiều phần tử                     |
| M7 | Negation              | Kiểm tra điều kiện phủ định                          |
| M0 | Other/Unclear         | Chưa thể phân loại                                      |


### **Chiều C — Điểm yếu của policy**

| ID | Category                       |
| -- | ------------------------------ |
| D1 | Compilation defect             |
| D2 | Overly strict surface matching |
| D3 | Missing semantic check         |
| D4 | Missing relationship check     |
| D5 | Requirement inconsistency      |
| D0 | Chưa xác định điểm yếu  |

## Proposed category: M8

- Name: Set membership checking
- Definition: Checks whether a value belongs to a set
  of accepted values.
- Evidence: task_418.rego, line 78, engine_set[engine]
- Status: Candidate, pending reviewer agreement
