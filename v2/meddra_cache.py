# meddra_cache.py
# -*- coding: utf-8 -*-
"""
MedDRA查询缓存管理器 - 全量内存加载版本

优化：启动时一次性加载所有 PT/SOC 数据到内存，后续查询直接查字典，无需任何数据库操作
"""

import sqlite3
from typing import Optional, Tuple, Dict
from config import SQLiteConfig, MedDRAConfig, DisplayConfig


class MedDRACache:
    """
    MedDRA数据库全量内存缓存
    
    特性：
    1. 启动时一次性加载所有数据到内存
    2. 查询时直接查字典，O(1) 时间复杂度
    3. 无需判断缓存命中，所有数据都在内存中
    """
    
    _instance: Optional['MedDRACache'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        # 全量数据字典
        self._pt_en_to_cn: Dict[str, str] = {}           # PT英文 -> PT中文
        self._pt_en_to_soc_code: Dict[str, str] = {}     # PT英文 -> SOC代码
        self._soc_code_to_en: Dict[str, str] = {}        # SOC代码 -> SOC英文
        self._soc_code_to_cn: Dict[str, str] = {}        # SOC代码 -> SOC中文
        self._llt_en_to_pt_en: Dict[str, str] = {}       # LLT英文 -> PT英文
        self._pt_code_to_en: Dict[str, str] = {}         # PT代码 -> PT英文
        
        # 最终查询缓存：PT英文 -> (PT中文, SOC英文, SOC中文)
        self._final_cache: Dict[str, Tuple[str, str, str]] = {}
        
        # 加载所有数据
        self._load_all_data()
    
    def _load_all_data(self):
        """一次性加载所有 MedDRA 数据到内存"""
        print("正在加载 MedDRA 数据到内存...")
        
        db_path = str(SQLiteConfig.get_db_path())
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # 1. 加载 PT 英文表 (ptE): pt_code, pt_name, soc_code
            print("  加载 PT 英文表...")
            cursor.execute("SELECT pt_code, pt_name, soc_code FROM ptE")
            for row in cursor.fetchall():
                pt_code, pt_name, soc_code = row
                if pt_name:
                    pt_name_upper = str(pt_name).upper().strip()
                    self._pt_en_to_soc_code[pt_name_upper] = str(soc_code) if soc_code else ''
                    self._pt_code_to_en[str(pt_code)] = pt_name_upper
            print(f"    已加载 {len(self._pt_en_to_soc_code)} 条 PT 英文记录")
            
            # 2. 加载 PT 中文表 (pt): pt_code, pt_name
            print("  加载 PT 中文表...")
            cursor.execute("SELECT pt_code, pt_name FROM pt")
            pt_code_to_cn = {}
            for row in cursor.fetchall():
                pt_code, pt_name = row
                if pt_code and pt_name:
                    pt_code_to_cn[str(pt_code)] = str(pt_name)
            
            # 建立 PT英文 -> PT中文 的映射
            cursor.execute("SELECT pt_code, pt_name FROM ptE")
            for row in cursor.fetchall():
                pt_code, pt_name_en = row
                if pt_code and pt_name_en:
                    pt_cn = pt_code_to_cn.get(str(pt_code), '')
                    if pt_cn:
                        self._pt_en_to_cn[str(pt_name_en).upper().strip()] = pt_cn
            print(f"    已建立 {len(self._pt_en_to_cn)} 条 PT 英中映射")
            
            # 3. 加载 SOC 英文表 (socE): soc_code, soc_name
            print("  加载 SOC 英文表...")
            cursor.execute("SELECT soc_code, soc_name FROM socE")
            for row in cursor.fetchall():
                soc_code, soc_name = row
                if soc_code and soc_name:
                    self._soc_code_to_en[str(soc_code)] = str(soc_name)
            print(f"    已加载 {len(self._soc_code_to_en)} 条 SOC 英文记录")
            
            # 4. 加载 SOC 中文表 (soc): soc_code, soc_name
            print("  加载 SOC 中文表...")
            cursor.execute("SELECT soc_code, soc_name FROM soc")
            for row in cursor.fetchall():
                soc_code, soc_name = row
                if soc_code and soc_name:
                    self._soc_code_to_cn[str(soc_code)] = str(soc_name)
            print(f"    已加载 {len(self._soc_code_to_cn)} 条 SOC 中文记录")
            
            # 5. 加载 LLT 英文表 (lltE): llt_name, pt_code
            print("  加载 LLT 英文表...")
            cursor.execute("SELECT llt_name, pt_code FROM lltE")
            for row in cursor.fetchall():
                llt_name, pt_code = row
                if llt_name and pt_code:
                    pt_en = self._pt_code_to_en.get(str(pt_code), '')
                    if pt_en:
                        self._llt_en_to_pt_en[str(llt_name).upper().strip()] = pt_en
            print(f"    已加载 {len(self._llt_en_to_pt_en)} 条 LLT -> PT 映射")
            
            # 6. 预构建最终查询缓存
            print("  预构建最终查询缓存...")
            self._prebuild_final_cache()
            
        finally:
            cursor.close()
            conn.close()
        
        print(f"MedDRA 数据加载完成！最终缓存包含 {len(self._final_cache)} 条记录")
    
    def _prebuild_final_cache(self):
        """预构建所有 PT 的最终查询结果"""
        not_found = MedDRAConfig.NOT_FOUND_VALUE
        comma_replace = DisplayConfig.COMMA_REPLACEMENT
        
        for pt_en_upper, soc_code in self._pt_en_to_soc_code.items():
            # PT 中文
            pt_cn = self._pt_en_to_cn.get(pt_en_upper, not_found)
            
            # SOC 英文和中文
            soc_en = self._soc_code_to_en.get(soc_code, not_found)
            soc_cn = self._soc_code_to_cn.get(soc_code, not_found)
            
            # 替换逗号
            if ',' in pt_cn:
                pt_cn = pt_cn.replace(',', comma_replace)
            if ',' in soc_en:
                soc_en = soc_en.replace(',', comma_replace)
            if ',' in soc_cn:
                soc_cn = soc_cn.replace(',', comma_replace)
            
            self._final_cache[pt_en_upper] = (pt_cn, soc_en, soc_cn)
    
    def get_pt_info(self, pt: str) -> Tuple[str, str, str]:
        """
        获取PT的中文名、SOC英文名、SOC中文名
        
        直接查字典，O(1) 时间复杂度
        """
        not_found = MedDRAConfig.NOT_FOUND_VALUE
        
        if not pt:
            return (not_found, not_found, not_found)
        
        pt_upper = str(pt).upper().strip()
        
        # 直接查最终缓存
        if pt_upper in self._final_cache:
            return self._final_cache[pt_upper]
        
        # 尝试通过 LLT 查找
        if pt_upper in self._llt_en_to_pt_en:
            actual_pt = self._llt_en_to_pt_en[pt_upper]
            if actual_pt in self._final_cache:
                result = self._final_cache[actual_pt]
                # 缓存这个 LLT 的结果，下次直接命中
                self._final_cache[pt_upper] = result
                return result
        
        # 找不到，返回默认值并缓存
        result = (not_found, not_found, not_found)
        self._final_cache[pt_upper] = result
        return result
    
    def get_cache_stats(self) -> dict:
        """获取缓存统计信息"""
        return {
            "pt_en_to_cn": len(self._pt_en_to_cn),
            "soc_code_to_en": len(self._soc_code_to_en),
            "soc_code_to_cn": len(self._soc_code_to_cn),
            "llt_to_pt": len(self._llt_en_to_pt_en),
            "final_cache": len(self._final_cache),
        }
    
    def clear_cache(self):
        """清空缓存（一般不需要调用）"""
        self._final_cache.clear()
    
    def close(self):
        """关闭（全量加载模式下无需关闭数据库连接）"""
        pass
    
    # ===== 兼容原接口 =====
    
    def selectData2(self, sql: str) -> Optional[tuple]:
        """兼容原 SqliteDB.selectData2 接口（不推荐使用）"""
        db_path = str(SQLiteConfig.get_db_path())
        conn = sqlite3.connect(db_path)
        try:
            cursor = conn.cursor()
            cursor.execute(sql)
            result = cursor.fetchone()
            cursor.close()
            return result
        except:
            return None
        finally:
            conn.close()
    
    def closeDB(self):
        """兼容原 SqliteDB.closeDB 接口"""
        pass


# 全局单例实例
_meddra_cache: Optional[MedDRACache] = None


def get_meddra_cache() -> MedDRACache:
    """获取全局 MedDRA 缓存实例"""
    global _meddra_cache
    if _meddra_cache is None:
        _meddra_cache = MedDRACache()
    return _meddra_cache


# ============================================================
# 测试代码
# ============================================================
if __name__ == "__main__":
    import time
    
    print("=" * 60)
    print("MedDRA 全量内存加载测试")
    print("=" * 60)
    
    # 测试加载时间
    start = time.time()
    cache = get_meddra_cache()
    load_time = time.time() - start
    print(f"\n加载耗时: {load_time:.2f} 秒")
    
    # 显示统计信息
    stats = cache.get_cache_stats()
    print(f"\n缓存统计:")
    for key, value in stats.items():
        print(f"  {key}: {value:,}")
    
    # 测试查询速度
    test_pts = ["Nausea", "Vomiting", "Headache", "Death", "不存在的PT", "nausea"]
    
    print(f"\n查询测试:")
    for pt in test_pts:
        start = time.time()
        result = cache.get_pt_info(pt)
        query_time = (time.time() - start) * 1000000  # 微秒
        print(f"  {pt}: {result} ({query_time:.1f} μs)")
    
    # 批量查询性能测试
    print(f"\n批量查询性能测试 (1000次):")
    start = time.time()
    for _ in range(1000):
        for pt in test_pts:
            cache.get_pt_info(pt)
    batch_time = time.time() - start
    print(f"  6000 次查询耗时: {batch_time*1000:.2f} ms")
    print(f"  平均每次查询: {batch_time/6000*1000000:.2f} μs")