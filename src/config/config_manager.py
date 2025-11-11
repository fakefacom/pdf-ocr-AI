import json
import os
from pathlib import Path
from typing import Dict, Any, Optional

class ConfigManager:
    def __init__(self, config_path: str = None):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            # 默认配置文件路径：用户目录下的配置文件夹
            config_dir = os.path.join(str(Path.home()), '.legal_doc_system')
            os.makedirs(config_dir, exist_ok=True)
            config_path = os.path.join(config_dir, 'config.json')
        
        self.config_path = config_path
        self.config_data = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """
        从文件加载配置
        
        Returns:
            Dict: 配置数据
        """
        # 默认配置
        default_config = {
            'ocr': {
                'base_url': 'http://127.0.0.1:1224'
            },
            'ai': {
                'api_key': '',
                'base_url': 'https://api.deepseek.com/v1'
            },
            'database': {
                'path': os.path.join(str(Path.home()), 'legal_doc_system.db')
            },
            'system': {
                'theme': 'light',
                'language': 'zh_CN'
            }
        }
        
        # 如果配置文件存在，加载配置
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                    # 合并默认配置和用户配置
                    return self._merge_configs(default_config, user_config)
            except Exception as e:
                print(f"加载配置文件失败: {e}")
                # 返回默认配置
                return default_config
        else:
            # 保存默认配置
            self._save_config(default_config)
            return default_config
    
    def _merge_configs(self, default: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
        """
        合并配置
        
        Args:
            default: 默认配置
            user: 用户配置
            
        Returns:
            Dict: 合并后的配置
        """
        result = default.copy()
        
        for key, value in user.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                # 递归合并嵌套的字典
                result[key] = self._merge_configs(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def _save_config(self, config: Dict[str, Any]):
        """
        保存配置到文件
        
        Args:
            config: 配置数据
        """
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            
            # 保存配置
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            
            print(f"保存配置文件失败: {e}")
    
    def get_config(self):
        """
        获取所有配置数据
        
        Returns:
            Dict: 完整的配置数据
        """
        return self.config_data
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值
        
        Args:
            key: 配置键，支持点表示法，如 'ai.api_key'
            default: 默认值
            
        Returns:
            Any: 配置值
        """
        keys = key.split('.')
        value = self.config_data
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any) -> bool:
        """
        设置配置值
        
        Args:
            key: 配置键，支持点表示法，如 'ai.api_key'
            value: 配置值
            
        Returns:
            bool: 设置是否成功
        """
        keys = key.split('.')
        config = self.config_data
        
        # 导航到要修改的配置项的父级
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            elif not isinstance(config[k], dict):
                print(f"配置键 '{k}' 不是一个字典")
                return False
            config = config[k]
        
        # 设置值
        config[keys[-1]] = value
        
        # 保存配置
        self._save_config(self.config_data)
        return True
    
    def get_ocr_config(self) -> Dict[str, str]:
        """
        获取OCR配置
        
        Returns:
            Dict: OCR配置
        """
        return self.config_data.get('ocr', {})
    
    def set_ocr_config(self, ocr_config: Dict[str, str]) -> bool:
        """
        设置OCR配置
        
        Args:
            ocr_config: OCR配置
            
        Returns:
            bool: 设置是否成功
        """
        self.config_data['ocr'] = ocr_config
        self._save_config(self.config_data)
        return True
    
    def get_ai_config(self) -> Dict[str, str]:
        """
        获取AI配置
        
        Returns:
            Dict: AI配置
        """
        return self.config_data.get('ai', {})
    
    def set_ai_config(self, ai_config: Dict[str, str]) -> bool:
        """
        设置AI配置
        
        Args:
            ai_config: AI配置
            
        Returns:
            bool: 设置是否成功
        """
        self.config_data['ai'] = ai_config
        self._save_config(self.config_data)
        return True
    
    def get_database_config(self) -> Dict[str, str]:
        """
        获取数据库配置
        
        Returns:
            Dict: 数据库配置
        """
        return self.config_data.get('database', {})
    
    def set_database_config(self, db_config: Dict[str, str]) -> bool:
        """
        设置数据库配置
        
        Args:
            db_config: 数据库配置
            
        Returns:
            bool: 设置是否成功
        """
        self.config_data['database'] = db_config
        self._save_config(self.config_data)
        return True
    
    def get_system_config(self) -> Dict[str, str]:
        """
        获取系统配置
        
        Returns:
            Dict: 系统配置
        """
        return self.config_data.get('system', {})
    
    def set_system_config(self, system_config: Dict[str, str]) -> bool:
        """
        设置系统配置
        
        Args:
            system_config: 系统配置
            
        Returns:
            bool: 设置是否成功
        """
        self.config_data['system'] = system_config
        self._save_config(self.config_data)
        return True
    
    def reset_to_default(self):
        """
        重置配置到默认值
        """
        # 删除配置文件
        if os.path.exists(self.config_path):
            try:
                os.remove(self.config_path)
            except Exception as e:
                print(f"删除配置文件失败: {e}")
        
        # 重新加载默认配置
        self.config_data = self._load_config()
