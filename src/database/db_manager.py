import sqlite3
import os
from pathlib import Path

class DatabaseManager:
    def __init__(self, db_path=None):
        # 如果未指定数据库路径，使用默认路径
        if db_path is None:
            db_path = os.path.join(str(Path.home()), 'legal_doc_system.db')
        self.db_path = db_path
        self.conn = None
        self.cursor = None
        self._init_database()
    
    def _init_database(self):
        """初始化数据库，创建必要的表"""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.cursor = self.conn.cursor()
            self._create_tables()
        except Exception as e:
            print(f"数据库初始化错误: {e}")
    
    def _create_tables(self):
        """创建数据库表（内部方法）"""
        # 案件表
        
    def create_tables(self):
        """创建数据库表（公共方法）"""
        self._create_tables()
        # 先删除旧表以确保应用新结构
        self.cursor.execute('DROP TABLE IF EXISTS cases')
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            case_name TEXT NOT NULL,
            plaintiff_basic_info TEXT,  -- 原告信息
            defendant_basic_info TEXT,  -- 被告信息
            third_party_basic_info TEXT,  -- 第三人信息
            case_type TEXT,  -- 案由
            litigation_request TEXT,  -- 诉讼请求
            facts_reasons TEXT,  -- 事实理由
            jurisdiction_court TEXT,  -- 管辖法院
            dispute_focus TEXT,  -- 争议焦点
            applicable_law TEXT,  -- 法律适用
            case_number TEXT,  -- 案号
            court_session_date TEXT,  -- 开庭情况
            judgment_result TEXT,  -- 判决或调解情况
            trial_process TEXT,  -- 办案小结
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # 当事人表 - 完善当事人基本情况字段
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS parties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            party_type TEXT NOT NULL,  -- 原告、被告、第三人
            name TEXT NOT NULL,  -- 当事人姓名/名称
            gender TEXT,  -- 性别
            age INTEGER,  -- 年龄
            id_card TEXT,  -- 身份证号/统一社会信用代码
            address TEXT,  -- 地址
            contact_info TEXT,  -- 联系方式
            legal_representative TEXT,  -- 法定代表人
            legal_representative_position TEXT,  -- 法定代表人职务
            agent_name TEXT,  -- 委托代理人姓名
            agent_type TEXT,  -- 代理人类型（律师/公民代理等）
            agent_contact TEXT,  -- 代理人联系方式
            agent_affiliation TEXT,  -- 代理人所属机构
            business_license TEXT,  -- 营业执照信息
            organization_code TEXT,  -- 组织机构代码
            email TEXT,  -- 电子邮箱
            zip_code TEXT,  -- 邮政编码
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE
        )
        ''')
        
        # 证据表 - 完善证据信息字段
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS evidences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            evidence_name TEXT NOT NULL,  -- 证据名称
            evidence_type TEXT,  -- 证据类型（书证、物证、证人证言等）
            evidence_path TEXT,  -- 证据文件路径
            prove_object TEXT,  -- 证明对象
            evidence_content TEXT,  -- 证据内容摘要
            provider TEXT,  -- 证据提供方
            collection_time TEXT,  -- 收集时间
            examination_result TEXT,  -- 质证结果
            court_recognized INTEGER DEFAULT 0,  -- 法院是否采信
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE
        )
        ''')
        
        # 诉讼文件表
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS litigation_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            document_type TEXT NOT NULL,  -- 诉状、证据清单、聘请律师合同等
            document_path TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE
        )
        ''')
        
        self.conn.commit()
    
    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
    
    def execute_query(self, query, params=None):
        """执行SQL查询"""
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            self.conn.commit()
            return True
        except Exception as e:
            print(f"查询执行错误: {e}")
            self.conn.rollback()
            return False
    
    def fetch_all(self, query, params=None):
        """获取所有查询结果"""
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            return self.cursor.fetchall()
        except Exception as e:
            print(f"查询获取错误: {e}")
            return []
    
    def fetch_one(self, query, params=None):
        """获取单个查询结果"""
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            return self.cursor.fetchone()
        except Exception as e:
            print(f"查询获取错误: {e}")
            return None
    
    def insert_case(self, case_data):
        """插入案件信息"""
        try:
            # 只使用必填字段和少量关键字段，确保兼容性
            case_name = case_data.get('case_name', '未命名案件')
            
            # 插入数据 - 只插入必填字段和几个基本字段
            self.cursor.execute("""
            INSERT INTO cases (case_name, created_at, updated_at)
            VALUES (?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """, (case_name,))
            
            case_id = self.cursor.lastrowid
            self.conn.commit()
            return case_id
        except Exception as e:
            print(f"插入案件错误: {e}")
            self.conn.rollback()
            return None
    
    def update_case(self, case_id, case_data):
        """更新案件信息"""
        try:
            # 构建动态更新语句
            update_fields = []
            update_values = []
            
            # 允许更新的字段列表 - 根据新的表结构
            allowed_fields = ['case_name', 'plaintiff_basic_info', 'defendant_basic_info', 'third_party_basic_info',
                             'case_type', 'litigation_request', 'facts_reasons', 'jurisdiction_court',
                             'dispute_focus', 'applicable_law', 'case_number', 'court_session_date',
                             'judgment_result', 'trial_process']
            
            for key, value in case_data.items():
                if key in allowed_fields:
                    update_fields.append(f"{key} = ?")
                    update_values.append(value)
            
            if not update_fields:
                return True  # 没有需要更新的字段
            
            update_values.append(case_id)
            
            query = f"""
            UPDATE cases 
            SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """
            
            self.cursor.execute(query, update_values)
            self.conn.commit()
            return True
        except Exception as e:
            print(f"更新案件错误: {e}")
            self.conn.rollback()
            return False
    
    def delete_case(self, case_id):
        """删除案件"""
        try:
            # 由于设置了外键级联删除，删除案件时会自动删除相关的当事人、证据和诉讼文件
            self.cursor.execute("DELETE FROM cases WHERE id = ?", (case_id,))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"删除案件错误: {e}")
            self.conn.rollback()
            return False
    
    def update_party(self, party_id, party_data):
        """更新当事人信息"""
        try:
            # 构建动态更新语句
            update_fields = []
            update_values = []
            
            # 包含所有当事人字段的可更新字段列表
            party_fields = ['name', 'gender', 'age', 'id_card', 'address', 'contact_info',
                          'legal_representative', 'legal_representative_position', 'agent_name', 'agent_type',
                          'agent_contact', 'agent_affiliation', 'business_license', 'organization_code', 'email', 'zip_code']
            
            for key, value in party_data.items():
                if key in party_fields:
                    update_fields.append(f"{key} = ?")
                    update_values.append(value)
            
            if not update_fields:
                return True  # 没有需要更新的字段
            
            update_values.append(party_id)
            
            query = f"""
            UPDATE parties 
            SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """
            
            self.cursor.execute(query, update_values)
            self.conn.commit()
            return True
        except Exception as e:
            print(f"更新当事人错误: {e}")
            self.conn.rollback()
            return False
    
    def delete_party(self, party_id):
        """删除当事人"""
        try:
            self.cursor.execute("DELETE FROM parties WHERE id = ?", (party_id,))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"删除当事人错误: {e}")
            self.conn.rollback()
            return False
    
    def update_evidence(self, evidence_id, evidence_data):
        """更新证据信息"""
        try:
            # 构建动态更新语句
            update_fields = []
            update_values = []
            
            # 包含所有证据字段的可更新字段列表
            evidence_fields = ['evidence_name', 'evidence_type', 'evidence_path', 'prove_object',
                            'evidence_content', 'provider', 'collection_time', 'examination_result', 'court_recognized']
            
            for key, value in evidence_data.items():
                if key in evidence_fields:
                    update_fields.append(f"{key} = ?")
                    # 处理布尔值字段
                    if key == 'court_recognized':
                        update_values.append(1 if value else 0)
                    else:
                        update_values.append(value)
            
            if not update_fields:
                return True  # 没有需要更新的字段
            
            update_values.append(evidence_id)
            
            query = f"""
            UPDATE evidences 
            SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """
            
            self.cursor.execute(query, update_values)
            self.conn.commit()
            return True
        except Exception as e:
            print(f"更新证据错误: {e}")
            self.conn.rollback()
            return False
    
    def delete_evidence(self, evidence_id):
        """删除证据"""
        try:
            self.cursor.execute("DELETE FROM evidences WHERE id = ?", (evidence_id,))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"删除证据错误: {e}")
            self.conn.rollback()
            return False
    
    def insert_party(self, case_id, party_type, party_data):
        """插入当事人信息"""
        try:
            self.cursor.execute('''
            INSERT INTO parties (case_id, party_type, name, gender, age, id_card, address, contact_info,
                              legal_representative, legal_representative_position, agent_name, agent_type,
                              agent_contact, agent_affiliation, business_license, organization_code, email, zip_code)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                case_id,
                party_type,
                party_data.get('name'),  # 当事人姓名/名称
                party_data.get('gender'),  # 性别
                party_data.get('age'),  # 年龄
                party_data.get('id_card'),  # 身份证号/统一社会信用代码
                party_data.get('address'),  # 地址
                party_data.get('contact_info'),  # 联系方式
                party_data.get('legal_representative'),  # 法定代表人
                party_data.get('legal_representative_position'),  # 法定代表人职务
                party_data.get('agent_name'),  # 委托代理人姓名
                party_data.get('agent_type'),  # 代理人类型
                party_data.get('agent_contact'),  # 代理人联系方式
                party_data.get('agent_affiliation'),  # 代理人所属机构
                party_data.get('business_license'),  # 营业执照信息
                party_data.get('organization_code'),  # 组织机构代码
                party_data.get('email'),  # 电子邮箱
                party_data.get('zip_code')  # 邮政编码
            ))
            self.conn.commit()
            return self.cursor.lastrowid
        except Exception as e:
            print(f"插入当事人错误: {e}")
            self.conn.rollback()
            return None
    
    def get_parties_by_case_id(self, case_id):
        """获取案件的所有当事人"""
        return self.fetch_all(
            "SELECT * FROM parties WHERE case_id = ? ORDER BY party_type", 
            (case_id,)
        )
    
    def insert_evidence(self, case_id, evidence_data):
        """插入证据信息"""
        try:
            self.cursor.execute('''
            INSERT INTO evidences (case_id, evidence_name, evidence_type, evidence_path, prove_object,
                              evidence_content, provider, collection_time, examination_result, court_recognized)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                case_id,
                evidence_data.get('evidence_name', '').strip(),  # 证据名称
                evidence_data.get('evidence_type'),  # 证据类型
                evidence_data.get('evidence_path'),  # 证据文件路径
                evidence_data.get('prove_object'),  # 证明对象
                evidence_data.get('evidence_content'),  # 证据内容摘要
                evidence_data.get('provider'),  # 证据提供方
                evidence_data.get('collection_time'),  # 收集时间
                evidence_data.get('examination_result'),  # 质证结果
                1 if evidence_data.get('court_recognized') else 0  # 法院是否采信（布尔值转整数）
            ))
            self.conn.commit()
            return self.cursor.lastrowid
        except Exception as e:
            print(f"插入证据错误: {e}")
            self.conn.rollback()
            return None
    
    def get_evidences_by_case_id(self, case_id):
        """获取案件的所有证据"""
        return self.fetch_all(
            "SELECT * FROM evidences WHERE case_id = ? ORDER BY created_at", 
            (case_id,)
        )
    
    def get_case_with_details(self, case_id):
        """获取案件及其所有相关信息（当事人、证据、诉讼文件）"""
        try:
            # 获取案件基本信息
            case = self.get_case_by_id(case_id)
            if not case:
                return None
            
            # 构建完整的案件信息
            case_details = {
                'case': case,
                'plaintiffs': [],
                'defendants': [],
                'third_parties': [],
                'evidences': [],
                'documents': []
            }
            
            # 获取当事人信息并按类型分类
            parties = self.get_parties_by_case_id(case_id)
            for party in parties:
                party_dict = {
                    'id': party[0],
                    'party_type': party[2],
                    'name': party[3],
                    'gender': party[4],
                    'age': party[5],
                    'id_card': party[6],
                    'address': party[7],
                    'contact_info': party[8],
                    'legal_representative': party[9],
                    'legal_representative_position': party[10],
                    'agent_name': party[11],
                    'agent_type': party[12],
                    'agent_contact': party[13],
                    'agent_affiliation': party[14],
                    'business_license': party[15],
                    'organization_code': party[16],
                    'email': party[17],
                    'zip_code': party[18],
                    'created_at': party[19],
                    'updated_at': party[20]
                }
                
                if party[2] == '原告':
                    case_details['plaintiffs'].append(party_dict)
                elif party[2] == '被告':
                    case_details['defendants'].append(party_dict)
                elif party[2] == '第三人':
                    case_details['third_parties'].append(party_dict)
            
            # 获取证据信息
            evidences = self.get_evidences_by_case_id(case_id)
            for evidence in evidences:
                case_details['evidences'].append({
                    'id': evidence[0],
                    'evidence_name': evidence[2],
                    'evidence_type': evidence[3],
                    'evidence_path': evidence[4],
                    'prove_object': evidence[5],
                    'evidence_content': evidence[6],
                    'provider': evidence[7],
                    'collection_time': evidence[8],
                    'examination_result': evidence[9],
                    'court_recognized': bool(evidence[10]),
                    'created_at': evidence[11],
                    'updated_at': evidence[12]
                })
            
            # 获取诉讼文件信息
            documents = self.get_documents_by_case_id(case_id)
            for doc in documents:
                case_details['documents'].append({
                    'id': doc[0],
                    'document_type': doc[2],
                    'document_path': doc[3],
                    'created_at': doc[4]
                })
            
            return case_details
        except Exception as e:
            print(f"获取案件详情错误: {e}")
            return None
    
    def search_cases_by_keyword(self, keyword):
        """根据关键词搜索案件"""
        try:
            # 在多个字段中搜索关键词
            search_term = f"%{keyword}%"
            query = """
            SELECT * FROM cases 
            WHERE case_name LIKE ? OR case_number LIKE ? OR case_type LIKE ? 
            OR litigation_request LIKE ? OR facts_reasons LIKE ? OR jurisdiction_court LIKE ?
            OR dispute_focus LIKE ? OR applicable_law LIKE ? OR plaintiff_basic_info LIKE ?
            OR defendant_basic_info LIKE ? OR court_session_date LIKE ? OR judgment_result LIKE ?
            ORDER BY updated_at DESC
            """
            
            # 为每个LIKE参数提供搜索词
            params = (search_term,) * 12
            return self.fetch_all(query, params)
        except Exception as e:
            print(f"搜索案件错误: {e}")
            return []
    
    def get_parties_statistics(self, case_id):
        """获取案件当事人统计信息"""
        try:
            stats = {
                'plaintiff_count': 0,
                'defendant_count': 0,
                'third_party_count': 0
            }
            
            # 获取各类当事人数量
            result = self.fetch_one(
                "SELECT COUNT(*) FROM parties WHERE case_id = ? AND party_type = '原告'", 
                (case_id,)
            )
            if result:
                stats['plaintiff_count'] = result[0]
            
            result = self.fetch_one(
                "SELECT COUNT(*) FROM parties WHERE case_id = ? AND party_type = '被告'", 
                (case_id,)
            )
            if result:
                stats['defendant_count'] = result[0]
            
            result = self.fetch_one(
                "SELECT COUNT(*) FROM parties WHERE case_id = ? AND party_type = '第三人'", 
                (case_id,)
            )
            if result:
                stats['third_party_count'] = result[0]
            
            return stats
        except Exception as e:
            print(f"获取当事人统计错误: {e}")
            return None
    
    def insert_document(self, case_id, document_type, document_path):
        """插入诉讼文件信息"""
        try:
            self.cursor.execute('''
            INSERT INTO litigation_documents (case_id, document_type, document_path)
            VALUES (?, ?, ?)
            ''', (case_id, document_type, document_path))
            self.conn.commit()
            return self.cursor.lastrowid
        except Exception as e:
            print(f"插入诉讼文件错误: {e}")
            self.conn.rollback()
            return None
    
    def get_documents_by_case_id(self, case_id):
        """获取案件的所有诉讼文件"""
        return self.fetch_all(
            "SELECT * FROM litigation_documents WHERE case_id = ?", 
            (case_id,)
        )
    
    def get_all_cases(self):
        """获取所有案件"""
        return self.fetch_all("SELECT * FROM cases ORDER BY created_at DESC")
    
    def get_case_by_id(self, case_id):
        """通过ID获取案件"""
        try:
            return self.fetch_one("SELECT * FROM cases WHERE id = ?", (case_id,))
        except Exception as e:
            print(f"获取案件信息错误: {e}")
            return None
