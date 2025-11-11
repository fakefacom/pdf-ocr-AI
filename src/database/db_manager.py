import sqlite3
import os
from pathlib import Path

class DatabaseManager:
    def __init__(self, db_path=None):
        # 使用项目根目录下的数据库文件
        if db_path is None:
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            self.db_path = os.path.join(project_root, 'case_database.db')
        else:
            self.db_path = db_path
        
        print(f"Database path: {self.db_path}")
        # 确保数据库文件所在目录存在
        db_dir = os.path.dirname(self.db_path)
        if not os.path.exists(db_dir):
            os.makedirs(db_dir)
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
        # 先删除旧表以确保应用新结构
        self.cursor.execute('DROP TABLE IF EXISTS cases')
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            case_name TEXT NOT NULL,
            plaintiff_basic_info TEXT,
            defendant_basic_info TEXT,
            third_party_basic_info TEXT,
            case_type TEXT,
            litigation_request TEXT,
            facts_reasons TEXT,
            jurisdiction_court TEXT,
            evidence_group TEXT,
            dispute_focus TEXT,
            legal_application TEXT,
            case_number TEXT,
            trial_procedure TEXT,
            judgment_result TEXT,
            case_summary TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        
        # 当事人表 - 简化版本，仅保留必要字段
        self.cursor.execute('DROP TABLE IF EXISTS parties')
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS parties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            party_type TEXT NOT NULL,  -- 原告、被告、第三人
            name TEXT NOT NULL,  -- 当事人姓名/名称
            address TEXT,  -- 地址
            contact_info TEXT,  -- 联系方式
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE
        )
        ''')
        
        # 证据表 - 简化版本，仅保留必要字段
        self.cursor.execute('DROP TABLE IF EXISTS evidences')
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS evidences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            evidence_name TEXT NOT NULL,  -- 证据名称
            evidence_path TEXT,  -- 证据文件路径
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE
        )
        ''')
        
        # 提交表创建
        self.conn.commit()
        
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
            plaintiff_basic_info TEXT,
            defendant_basic_info TEXT,
            third_party_basic_info TEXT,
            case_type TEXT,
            litigation_request TEXT,
            facts_reasons TEXT,
            jurisdiction_court TEXT,
            evidence_group TEXT,
            dispute_focus TEXT,
            legal_application TEXT,
            case_number TEXT,
            trial_procedure TEXT,
            judgment_result TEXT,
            case_summary TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        
        # 当事人表 - 简化版本，仅保留必要字段
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS parties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            party_type TEXT NOT NULL,  -- 原告、被告、第三人
            name TEXT NOT NULL,  -- 当事人姓名/名称
            address TEXT,  -- 地址
            contact_info TEXT,  -- 联系方式
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE
        )
        ''')
        
        # 证据表 - 简化版本，仅保留必要字段
        self.cursor.execute('''
        CREATE TABLE IF NOT EXISTS evidences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            evidence_name TEXT NOT NULL,  -- 证据名称
            evidence_path TEXT,  -- 证据文件路径
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE
        )
        ''')
        
        # 删除未使用的litigation_documents表
        self.cursor.execute("DROP TABLE IF EXISTS litigation_documents")
        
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
        """插入完整的案件信息，保存AI分析得到的所有字段"""
        print("[DB] 开始处理案件插入请求...")
        print(f"[DB] 接收到的案件数据字段数量: {len(case_data)}")
        print(f"[DB] 接收到的案件数据字段: {list(case_data.keys())}")
        
        try:
            # 检查数据库连接
            if not hasattr(self, 'conn') or self.conn is None:
                print("[DB] 数据库连接不存在，重新初始化...")
                self._init_database()
            
            # 重新获取游标
            if not hasattr(self, 'cursor') or self.cursor is None:
                print("[DB] 游标不存在，重新获取...")
                self.cursor = self.conn.cursor()
            
            # 添加时间戳前缀确保案件名称唯一
            from datetime import datetime
            case_name = case_data.get('case_name', '未命名案件')
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]  # 更精确的时间戳
            unique_case_name = f"[{timestamp}] {case_name}"
            
            print(f"[DB] 生成唯一案件名称: {unique_case_name}")
            
            # 构建SQL插入语句，包含所有可能的字段
            # 先检查数据库中实际存在的列
            self.cursor.execute("PRAGMA table_info(cases)")
            columns = [column[1] for column in self.cursor.fetchall()]
            
            print(f"[DB] 数据库表中存在的列: {columns}")
            
            # 准备要插入的字段和值
            fields = ['case_name', 'created_at', 'updated_at']
            values = [unique_case_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
            
            # 添加标准案件字段
            standard_fields = [
                'plaintiff_basic_info', 'defendant_basic_info', 'third_party_basic_info',
                'case_type', 'litigation_request', 'facts_reasons',
                'jurisdiction_court', 'evidence_group', 'dispute_focus',
                'legal_application', 'case_number', 'trial_procedure',
                'judgment_result', 'case_summary'
            ]
            
            # 添加AI分析可能使用的其他字段名称变体
            ai_field_mapping = {
                'title': 'case_name',
                'document_name': 'case_name',
                'claims': 'litigation_request',
                'facts': 'facts_reasons',
                'background': 'facts_reasons',
                'focus_points': 'dispute_focus',
                'laws_applied': 'legal_application',
                'result': 'judgment_result',
                'outcome': 'judgment_result'
            }
            
            # 处理标准字段
            for field in standard_fields:
                if field in case_data and case_data[field] is not None:
                    value = case_data[field]
                    # 确保字符串值不为空
                    if isinstance(value, str) and value.strip():
                        fields.append(field)
                        values.append(value)
                        print(f"[DB] 添加标准字段: {field}")
                    elif not isinstance(value, str):
                        fields.append(field)
                        values.append(str(value))
                        print(f"[DB] 添加非字符串标准字段: {field}")
            
            # 处理AI字段变体
            for ai_field, standard_field in ai_field_mapping.items():
                # 只有当标准字段不存在时才使用AI字段变体
                if (ai_field in case_data and case_data[ai_field] is not None and
                    standard_field not in fields):
                    value = case_data[ai_field]
                    if isinstance(value, str) and value.strip():
                        fields.append(standard_field)
                        values.append(value)
                        print(f"[DB] 添加AI字段变体 {ai_field} 到 {standard_field}")
            
            # 处理其他可能的字段，确保不遗漏任何信息
            for key, value in case_data.items():
                # 跳过已经处理过的字段
                if key in fields or key in ai_field_mapping:
                    continue
                
                # 如果字段存在于表中，并且值有效
                if key in columns and value is not None:
                    if isinstance(value, str) and value.strip():
                        fields.append(key)
                        values.append(value)
                        print(f"[DB] 添加额外字段: {key}")
                    elif not isinstance(value, str):
                        fields.append(key)
                        values.append(str(value))
                        print(f"[DB] 添加非字符串额外字段: {key}")
            
            # 构建插入语句
            placeholders = ', '.join(['?' for _ in values])
            field_str = ', '.join(fields)
            sql = f"INSERT INTO cases ({field_str}) VALUES ({placeholders})"
            
            print(f"[DB] 执行SQL: {sql}")
            print(f"[DB] 插入字段数量: {len(fields)}")
            print(f"[DB] 插入字段列表: {fields}")
            
            # 执行插入操作
            self.cursor.execute(sql, values)
            
            # 立即提交以确保数据被写入
            self.conn.commit()
            print("[DB] 事务已提交")
            
            # 获取插入的ID
            case_id = self.cursor.lastrowid
            print(f"[DB] 新案件插入成功，ID: {case_id}, 名称: {unique_case_name}")
            print(f"[DB] 成功插入的字段数量: {len(fields)}")
            
            # 立即查询验证并获取完整记录
            self.cursor.execute(f"SELECT id, case_name, created_at FROM cases WHERE id = ?", (case_id,))
            inserted_record = self.cursor.fetchone()
            
            if inserted_record:
                print(f"[DB] 案件验证成功，ID {case_id} 存在于数据库中")
                print(f"[DB] 验证信息: ID={inserted_record[0]}, 名称={inserted_record[1]}, 创建时间={inserted_record[2]}")
                
                # 立即执行一个额外的查询来确保数据真的持久化
                self.cursor.execute("SELECT COUNT(*) FROM cases WHERE id = ?", (case_id,))
                count = self.cursor.fetchone()[0]
                print(f"[DB] 额外验证：案件数量为 {count}")
                
                return case_id
            else:
                print(f"[DB] 警告：案件ID {case_id} 返回了ID但在数据库中未找到")
                # 尝试获取最新的案件ID
                self.cursor.execute("SELECT MAX(id) FROM cases")
                max_id = self.cursor.fetchone()[0]
                print(f"[DB] 数据库中最大的案件ID是: {max_id}")
                
                # 强制再次提交，确保事务完成
                self.conn.commit()
                return case_id  # 仍然返回lastrowid，即使验证失败
                
        except Exception as e:
            # 发生错误时回滚事务
            try:
                if hasattr(self, 'conn') and self.conn is not None:
                    print(f"[DB] 发生错误，执行回滚...")
                    self.conn.rollback()
            except Exception as rollback_err:
                print(f"[DB] 回滚失败: {rollback_err}")
            
            print(f"[DB] 插入案件时发生错误: {e}")
            import traceback
            error_detail = traceback.format_exc()
            print(f"[DB] 错误详情: {error_detail}")
            
            # 尝试重新连接并恢复
            try:
                print("[DB] 尝试重新连接数据库...")
                self._init_database()
            except Exception as reconn_err:
                print(f"[DB] 重新连接失败: {reconn_err}")
            
            return None
    
    def insert_party(self, case_id, party_type, party_data):
        """插入当事人信息到parties表，确保数据完整性"""
        print(f"[DB] 开始插入当事人信息，案件ID: {case_id}, 类型: {party_type}")
        
        try:
            # 验证连接
            if not hasattr(self, 'conn') or self.conn is None:
                self._init_database()
                
            if not hasattr(self, 'cursor') or self.cursor is None:
                self.cursor = self.conn.cursor()
            
            # 准备当事人数据
            name = party_data.get('name', '')
            address = party_data.get('address', '')
            contact_info = party_data.get('contact_info', '')
            
            # 验证必要字段
            if not name:
                print(f"[DB] 警告: 当事人名称为空，案件ID: {case_id}")
                name = f"未命名{party_type}"
            
            print(f"[DB] 插入{party_type}: {name}")
            
            # 执行插入
            sql = """
            INSERT INTO parties (case_id, party_type, name, address, contact_info, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
            
            self.cursor.execute(sql, (case_id, party_type, name, address, contact_info))
            
            # 立即提交
            self.conn.commit()
            
            party_id = self.cursor.lastrowid
            print(f"[DB] 当事人插入成功，ID: {party_id}")
            
            # 验证插入
            self.cursor.execute("SELECT id FROM parties WHERE id = ?", (party_id,))
            if self.cursor.fetchone():
                print(f"[DB] 当事人验证成功，ID: {party_id}")
            else:
                print(f"[DB] 警告: 当事人插入后验证失败")
                
            return party_id
            
        except Exception as e:
            print(f"[DB] 插入当事人时出错: {e}")
            import traceback
            print(f"[DB] 错误详情: {traceback.format_exc()}")
            
            if hasattr(self, 'conn') and self.conn is not None:
                try:
                    self.conn.rollback()
                except:
                    pass
            
            return None
    
    def insert_evidence(self, case_id, evidence_name, evidence_path=''):
        """插入证据信息到evidences表，确保数据完整性"""
        print(f"[DB] 开始插入证据信息，案件ID: {case_id}, 名称: {evidence_name}")
        
        try:
            # 验证连接
            if not hasattr(self, 'conn') or self.conn is None:
                self._init_database()
                
            if not hasattr(self, 'cursor') or self.cursor is None:
                self.cursor = self.conn.cursor()
            
            # 验证必要字段
            if not evidence_name:
                print(f"[DB] 警告: 证据名称为空，案件ID: {case_id}")
                evidence_name = "未命名证据"
            
            # 执行插入
            sql = """
            INSERT INTO evidences (case_id, evidence_name, evidence_path, created_at, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
            
            self.cursor.execute(sql, (case_id, evidence_name, evidence_path))
            
            # 立即提交
            self.conn.commit()
            
            evidence_id = self.cursor.lastrowid
            print(f"[DB] 证据插入成功，ID: {evidence_id}")
            
            # 验证插入
            self.cursor.execute("SELECT id FROM evidences WHERE id = ?", (evidence_id,))
            if self.cursor.fetchone():
                print(f"[DB] 证据验证成功，ID: {evidence_id}")
            else:
                print(f"[DB] 警告: 证据插入后验证失败")
                
            return evidence_id
            
        except Exception as e:
            print(f"[DB] 插入证据时出错: {e}")
            import traceback
            print(f"[DB] 错误详情: {traceback.format_exc()}")
            
            if hasattr(self, 'conn') and self.conn is not None:
                try:
                    self.conn.rollback()
                except:
                    pass
            
            return None
    
    def update_case(self, case_id, case_data):
        """更新案件信息"""
        # 确保case_id是整数类型
        try:
            case_id = int(case_id)
        except (ValueError, TypeError):
            return False
        
        # 验证数据库连接
        if not hasattr(self, 'conn') or self.conn is None:
            self._init_database()
        
        # 再次检查连接
        if not hasattr(self, 'conn') or self.conn is None:
            return False
        
        try:
            # 重新获取游标
            self.cursor = self.conn.cursor()
            
            # 检查案件是否存在
            self.cursor.execute("SELECT id FROM cases WHERE id = ?", (case_id,))
            if not self.cursor.fetchone():
                return False  # 案件不存在
            
            # 只更新基本字段，这些字段在数据库中肯定存在
            update_fields = []
            update_values = []
            
            # 只使用最基本的字段，避免列名不匹配问题
            if 'case_name' in case_data:
                update_fields.append("case_name = ?")
                update_values.append(str(case_data['case_name']) if case_data['case_name'] is not None else "")
            
            # 尝试获取数据库中实际存在的列
            self.cursor.execute("PRAGMA table_info(cases)")
            columns = [column[1] for column in self.cursor.fetchall()]
            
            # 尝试添加其他可能存在的字段，但只添加数据库中实际存在的列
            optional_fields = [
                ('plaintiff_info', 'plaintiff_basic_info'),  # 支持旧名称和新名称
                ('defendant_info', 'defendant_basic_info'),
                ('third_party_info', 'third_party_basic_info'),
                ('case_type', 'case_type'),
                ('litigation_request', 'litigation_request'),
                ('facts_reasons', 'facts_reasons'),
                # 添加所有其他cases表中定义的字段
                ('jurisdiction_court', 'jurisdiction_court'),
                ('evidence_group', 'evidence_group'),
                ('dispute_focus', 'dispute_focus'),
                ('applicable_law', 'applicable_law'),
                ('legal_application', 'applicable_law'),  # 支持新的字段名
                ('case_number', 'case_number'),
                ('court_session_date', 'court_session_date'),
                ('trial_procedure', 'court_session_date'),  # 支持新的字段名
                ('judgment_result', 'judgment_result'),
                ('trial_process', 'trial_process'),
                ('case_summary', 'trial_process')  # 支持新的字段名
            ]
            
            # 检查每个可选字段
            for ui_key, db_key in optional_fields:
                # 先检查UI字段名是否存在于case_data中
                if ui_key in case_data:
                    # 如果数据库中存在对应的列，则添加到更新字段
                    if db_key in columns:
                        update_fields.append(f"{db_key} = ?")
                        update_values.append(str(case_data[ui_key]) if case_data[ui_key] is not None else "")
                # 也检查直接使用数据库列名的情况
                elif db_key in case_data and db_key in columns:
                    update_fields.append(f"{db_key} = ?")
                    update_values.append(str(case_data[db_key]) if case_data[db_key] is not None else "")
            
            # 如果没有字段需要更新
            if not update_fields:
                return True  # 没有需要更新的字段，但案件存在
            
            # 添加case_id到参数列表
            update_values.append(case_id)
            
            # 构建查询
            query = f"UPDATE cases SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
            
            # 执行更新
            self.cursor.execute(query, update_values)
            
            # 提交事务
            self.conn.commit()
            return True
            
        except Exception:
            # 发生错误，尝试回滚
            try:
                if hasattr(self, 'conn') and self.conn is not None:
                    self.conn.rollback()
            except Exception:
                pass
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
        """根据关键词搜索案件，返回带字段名的列表"""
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
            self.cursor.execute(query, params)
            
            # 获取列名
            columns = [desc[0] for desc in self.cursor.description]
            # 构建字典列表
            results = []
            for row in self.cursor.fetchall():
                row_dict = {}
                for i, value in enumerate(row):
                    if i < len(columns):
                        row_dict[columns[i]] = value
                results.append(row_dict)
            return results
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
        """获取所有案件，返回带字段名的列表"""
        try:
            self.cursor.execute("SELECT * FROM cases ORDER BY created_at DESC")
            # 获取列名
            columns = [desc[0] for desc in self.cursor.description]
            # 构建字典列表
            results = []
            for row in self.cursor.fetchall():
                row_dict = {}
                for i, value in enumerate(row):
                    if i < len(columns):
                        row_dict[columns[i]] = value
                results.append(row_dict)
            return results
        except Exception as e:
            print(f"获取所有案件错误: {e}")
            return []
    
    def get_case_by_id(self, case_id):
        """通过ID获取案件，返回带字段名的字典"""
        try:
            self.cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
            # 获取列名
            columns = [desc[0] for desc in self.cursor.description]
            # 获取单行数据
            row = self.cursor.fetchone()
            if row:
                # 构建字典
                row_dict = {}
                for i, value in enumerate(row):
                    if i < len(columns):
                        row_dict[columns[i]] = value
                return row_dict
            return None
        except Exception as e:
            print(f"获取案件信息错误: {e}")
            return None
