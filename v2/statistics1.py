# statistics1.py
# -*- coding: utf-8 -*-
"""
统计 abcd 值，为每一个 PT 计算信号检测算法所需的 a, b, c, d 值

优化内容：
1. Excel 文件一次性读取所有 sheet
2. 使用字典索引替代 DataFrame 查找
3. 预计算总数，避免重复查找
4. 修复：总数计算时不再无条件内连接 indi 表，防止结果为 0
5. [NEW] 将 _count_pt_in_all_reports 的 N 次查询合并为 1 次 GROUP BY 查询，大幅提升速度
6. [FIX] 移除对 drug_ps1 表的依赖，直接使用 drug 表 + role_cod 条件
"""

import pandas as pd
from mysqlDB import MysqlDB
from config import (
    DateConfig, ValidationConfig, DrugRoleConfig,
    FileNameConfig, ColumnConfig
)


class Statistics:
    def __init__(self, db, file, marketDate=None, sex=None, indi=None, age=None):
        # 默认日期范围
        if marketDate is None:
            marketDate = DateConfig.get_default_date_range()

        self.file = file
        self.db = db

        # 一次性读取所有 sheet
        self._load_excel_data(file)

        self.marketDate = marketDate
        self._build_conditions(marketDate, sex, indi, age)
        self._calculate_total()

        # 构建 PT 到值的快速索引 (a值)
        self._build_pt_indexes()
        
        # [NEW] 预计算所有 PT 的背景计数 (c+a值)
        self._precalculate_background_counts()

    # ------------------------------------------------------------------ #
    # 工具方法
    # ------------------------------------------------------------------ #
    def _clean_condition(self, cond: str) -> str:
        """
        去掉条件字符串前缀的 and / 空白，方便在 WHERE 中拼接
        """
        if not cond:
            return ''
        return cond.strip().lstrip('and').strip()

    # ------------------------------------------------------------------ #
    # 数据加载与索引
    # ------------------------------------------------------------------ #
    def _load_excel_data(self, file):
        """一次性读取 Excel 的所有 sheet"""
        sheet_names = FileNameConfig.SHEET_NAMES

        excel_file = pd.ExcelFile(file)

        self.ptdf = pd.read_excel(excel_file, sheet_name=sheet_names['pt_stat'])
        self.sexdf = pd.read_excel(excel_file, sheet_name=sheet_names['sex_stat'])
        self.agedf = pd.read_excel(excel_file, sheet_name=sheet_names['age_stat'])
        self.ctydf = pd.read_excel(excel_file, sheet_name=sheet_names['cty_stat'])

        excel_file.close()

    def _build_pt_indexes(self):
        """
        构建 PT 到数值的快速索引字典
        避免每次查询都进行 DataFrame 过滤
        """
        index_col = ColumnConfig.STAT_PT_INDEX_NAME
        total_col = ColumnConfig.STAT_TOTAL_COLUMN
        total_row = ColumnConfig.STAT_PT_TOTAL_ROW

        # PT 计数索引
        self._pt_count_index = {}
        self._pt_total = 0
        for _, row in self.ptdf.iterrows():
            pt = row[index_col]
            if pt == total_row:
                self._pt_total = int(row[total_col])
            else:
                self._pt_count_index[pt] = int(row[total_col])

        # 性别索引: {pt: {'F': count, 'M': count}}
        self._sex_index = {}
        self._sex_total = {}
        for _, row in self.sexdf.iterrows():
            pt = row.get(index_col, row.name) if index_col in self.sexdf.columns else row.name
            if pt == total_row:
                for col in self.sexdf.columns:
                    if col not in [index_col, total_col]:
                        self._sex_total[col] = int(row[col]) if pd.notna(row[col]) else 0
            else:
                self._sex_index[pt] = {}
                for col in self.sexdf.columns:
                    if col not in [index_col, total_col]:
                        self._sex_index[pt][col] = int(row[col]) if pd.notna(row[col]) else 0

        # 为索引模式的 DataFrame 单独处理
        if index_col not in self.sexdf.columns:
            self._rebuild_index_from_df(self.sexdf, self._sex_index, self._sex_total, total_row)
        if index_col not in self.agedf.columns:
            self._rebuild_index_from_df(self.agedf, {}, {}, total_row, 'age')
        if index_col not in self.ctydf.columns:
            self._rebuild_index_from_df(self.ctydf, {}, {}, total_row, 'cty')

        # 年龄索引
        self._age_index = {}
        self._age_total = {}
        self._build_pivot_index(self.agedf, self._age_index, self._age_total, index_col, total_col, total_row)

        # 地区索引
        self._cty_index = {}
        self._cty_total = {}
        self._build_pivot_index(self.ctydf, self._cty_index, self._cty_total, index_col, total_col, total_row)

    def _build_pivot_index(self, df, index_dict, total_dict, index_col, total_col, total_row):
        """为 pivot table 类型的 DataFrame 构建索引"""
        if index_col in df.columns:
            for _, row in df.iterrows():
                pt = row[index_col]
                if pt == total_row:
                    for col in df.columns:
                        if col not in [index_col, total_col]:
                            total_dict[col] = int(row[col]) if pd.notna(row[col]) else 0
                    total_dict[total_col] = int(row[total_col]) if total_col in df.columns and pd.notna(row[total_col]) else 0
                else:
                    index_dict[pt] = {total_col: 0}
                    for col in df.columns:
                        if col == index_col:
                            continue
                        index_dict[pt][col] = int(row[col]) if pd.notna(row[col]) else 0
        else:
            # index 作为 PT 名称
            for pt in df.index:
                if pt == total_row:
                    for col in df.columns:
                        total_dict[col] = int(df.loc[pt, col]) if pd.notna(df.loc[pt, col]) else 0
                else:
                    index_dict[pt] = {}
                    for col in df.columns:
                        index_dict[pt][col] = int(df.loc[pt, col]) if pd.notna(df.loc[pt, col]) else 0

    def _rebuild_index_from_df(self, df, index_dict, total_dict, total_row, type_name=''):
        """从以 index 为 PT 的 DataFrame 重建索引"""
        total_col = ColumnConfig.STAT_TOTAL_COLUMN
        for pt in df.index:
            if pt == total_row:
                for col in df.columns:
                    total_dict[col] = int(df.loc[pt, col]) if pd.notna(df.loc[pt, col]) else 0
            else:
                index_dict[pt] = {}
                for col in df.columns:
                    index_dict[pt][col] = int(df.loc[pt, col]) if pd.notna(df.loc[pt, col]) else 0

    # ------------------------------------------------------------------ #
    # 条件构建
    # ------------------------------------------------------------------ #
    def _build_conditions(self, marketDate, sex, indi, age):
        """构建 SQL 条件（仅保存字符串片段，后续拼接时清理前导 and）"""
        flag = 0 if marketDate == ValidationConfig.EMPTY_DATE_CONDITION else 1
        self.dateCondition = (
            f" and fda_dt between '{marketDate[0]}' and '{marketDate[1]}'"
            if flag else ''
        )

        self.sex = sex
        self.sexCondition = f" and sex like '{sex}' " if sex else ''

        self.indi = indi
        flag = 0 if indi == ValidationConfig.EMPTY_INDI_CONDITION else 1
        if flag and indi:
            conditions = [f" indi_pt like '{i}' " for i in indi]
            self.indiCondition = " and (" + "or".join(conditions) + ")"
        else:
            self.indiCondition = ''

        self.age = age
        flag = 0 if age == ValidationConfig.EMPTY_AGE_CONDITION else 1
        if flag and age:
            dl = dict(age[0])
            du = dict(age[1])
            conditions = []
            for cod in dl:
                conditions.append(
                    f"( age_cod like '{cod}' and age between '{dl[cod]}' and '{du[cod]}' )"
                )
            self.ageCondition = " and (" + " or".join(conditions) + ")"
        else:
            self.ageCondition = ''

    # ------------------------------------------------------------------ #
    # 关键修复：总数计算
    # ------------------------------------------------------------------ #
    def _calculate_total(self):
        """
        计算总不良反应数
        修复点：只有在存在适应症条件时才 join indi，否则不要内连接 indi，避免结果为 0。
        """
        base_join = """
            FROM drug
            JOIN demo ON drug.primaryid = demo.primaryid
        """
        where_clauses = [f"drug.role_cod LIKE '{DrugRoleConfig.DEFAULT_ROLE}'"]

        if self.dateCondition:
            where_clauses.append(self._clean_condition(self.dateCondition))
        if self.sexCondition:
            where_clauses.append(self._clean_condition(self.sexCondition))
        if self.ageCondition:
            # age 在 demo 表
            where_clauses.append(self._clean_condition(self.ageCondition))

        join_indi = ""
        if self.indiCondition:
            # 只有当有适应症条件时才连接 indi
            join_indi = " JOIN indi ON drug.primaryid = indi.primaryid "
            where_clauses.append(self._clean_condition(self.indiCondition))

        inner_sql = f"""
            SELECT drug.primaryid
            {base_join}
            {join_indi}
            WHERE {" AND ".join(where_clauses)}
        """

        tol_sql = f"""
            SELECT COUNT(pt)
            FROM reac
            WHERE primaryid IN ({inner_sql})
        """

        res = self.db.executeSQL(tol_sql)
        self.tol = res[0][0] if res else 0

    # ------------------------------------------------------------------ #
    # [NEW] 预计算背景计数 
    # ------------------------------------------------------------------ #
    def _precalculate_background_counts(self):
        """
        一次性查询所有 PT 在背景数据中的计数 (c + a)。
        替代原 _count_pt_in_all_reports 中的单次查询。
        
        [FIX] 直接使用 drug 表 + role_cod 条件，移除对 drug_ps1 的依赖
        """
        print("  正在预计算所有 PT 的背景计数 (Batch Query)...")
        self._background_pt_counts = {}

        # 直接使用 drug 表，添加 role_cod 条件
        sql = f"""
            SELECT pt, COUNT(*) 
            FROM reac
            WHERE primaryid IN (
                SELECT drug.primaryid FROM drug
                JOIN demo ON drug.primaryid = demo.primaryid
                WHERE drug.role_cod LIKE '{DrugRoleConfig.DEFAULT_ROLE}'
                {self.dateCondition}
                {self.sexCondition}
            )
            GROUP BY pt
        """
        
        res = self.db.executeSQL(sql)

        # 将结果存入字典
        # 为了模拟 SQL LIKE 的大小写不敏感特性，我们将 Key 转为大写存储
        if res:
            for row in res:
                pt_name = str(row[0]).upper().strip()
                count = int(row[1])
                self._background_pt_counts[pt_name] = count
        
        print(f"  背景计数预计算完成，缓存了 {len(self._background_pt_counts)} 个 PT。")

    # ------------------------------------------------------------------ #
    # 公开接口
    # ------------------------------------------------------------------ #
    def ptInfoGet2(self):
        """得到待遍历的 PT 列表"""
        ptls = list(self._pt_count_index.keys())
        ptls_ = []
        for pt in ptls:
            if isinstance(pt, float):
                pt = 'null'
            ptls_.append(str(pt).strip())
        return list(set(ptls_))

    # ------------------------------------------------------------------ #
    # a b c d 计算
    # ------------------------------------------------------------------ #
    def _count_pt_in_all_reports(self, tarPT: str) -> int:
        """
        统计指定 PT 在所有报告中的计数（c + a），用于计算 c。
        [优化]：不再查询数据库，直接从预计算的字典中获取。
        """
        if not tarPT:
            return 0
            
        # 转换为大写进行查找，匹配 SQL 的不区分大小写特性
        key = str(tarPT).upper().strip()
        return self._background_pt_counts.get(key, 0)

    def abcd_Tab(self, tarPT):
        """
        计算目标 PT 的 a, b, c, d 值
        """
        total_col = ColumnConfig.STAT_TOTAL_COLUMN

        # a 与总数来自预构建索引
        a = self._pt_count_index.get(tarPT, 0)
        total = self._pt_total
        b = total - a

        # 计算 c：全局该 PT 计数减去 a
        count_all = self._count_pt_in_all_reports(tarPT)
        
        # 理论上 count_all (c+a) 应该 >= a，但由于数据源可能存在微小差异，做个保护
        c = max(0, count_all - a)
        d = self.tol - a - b - c
        return a, b, c, d

    def abcd_Tab_sex(self, tarPT):
        """
        计算性别差异化的 a, b, c, d 值
        """
        total_col = ColumnConfig.STAT_TOTAL_COLUMN

        pt_data = self._sex_index.get(tarPT, {})
        a = pt_data.get('F', 0)
        b = pt_data.get('M', 0)
        c = self._sex_total.get('F', 0) - a
        d = self._sex_total.get('M', 0) - b
        return a, b, c, d

    def abcd_Tab_age(self, tarPT, age_grp='E'):
        """
        计算年龄差异化的 a, b, c, d 值
        """
        total_col = ColumnConfig.STAT_TOTAL_COLUMN

        pt_data = self._age_index.get(tarPT, {})
        a = pt_data.get(age_grp, 0)
        b = pt_data.get(total_col, 0) - a
        c = self._age_total.get(age_grp, 0) - a
        d = self._age_total.get(total_col, 0) - a - b - c
        return a, b, c, d

    def abcd_Tab_region(self, tarPT, region='CN'):
        """
        计算地区差异化的 a, b, c, d 值
        """
        total_col = ColumnConfig.STAT_TOTAL_COLUMN

        pt_data = self._cty_index.get(tarPT, {})
        a = pt_data.get(region, 0)
        b = pt_data.get(total_col, 0) - a
        c = self._cty_total.get(region, 0) - a
        d = self._cty_total.get(total_col, 0) - a - b - c
        return a, b, c, d


if __name__ == "__main__":
    from config import MySQLConfig, AgeConfig, RegionConfig

    db = MysqlDB()
    file = "Pembrolizumab&Pembrolizumab injection&Keytruda10271621stat_pt_msg.xlsx"
    stat = Statistics(db, file)
    ptls = stat.ptInfoGet2()

    pt = "Death"
    a, b, c, d = stat.abcd_Tab(pt)
    print(a, b, c, d)