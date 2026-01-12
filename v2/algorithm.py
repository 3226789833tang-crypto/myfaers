# -*- coding: utf-8 -*-
"""
信号检测算法实现
"""

import math
from scipy import stats
from config import AlgorithmConfig, DisplayConfig


class Algorithm:
    def __init__(self, a, b, c, d):
        self.a = a
        self.b = b
        self.c = c
        self.d = d
    
    def RORMethod(self):
        """ROR方法"""
        a, b, c, d = self.a, self.b, self.c, self.d
        cfg = AlgorithmConfig.ROR
        yes, no = DisplayConfig.SIGNAL_YES, DisplayConfig.SIGNAL_NO
        
        try:
            if b != 0 and c != 0:
                ROR = (a * d) / (b * c)
                d_sum = 1/a + 1/b + 1/c + 1/d
                CI_95_1 = math.exp(math.log(ROR) + cfg.Z_SCORE * math.sqrt(d_sum))
                CI_95_2 = math.exp(math.log(ROR) - cfg.Z_SCORE * math.sqrt(d_sum))
                CI_95_min = min(CI_95_1, CI_95_2)
                CI_95_max = max(CI_95_1, CI_95_2)
                log2ROR = math.log(ROR, 2)
                
                if a >= cfg.MIN_REPORT_COUNT and CI_95_min > cfg.CI_LOWER_THRESHOLD:
                    return [ROR, CI_95_min, CI_95_max, log2ROR, yes]
                else:
                    return [ROR, CI_95_min, CI_95_max, log2ROR, no]
            else:
                return [0, 0, 0, 0, no]
        except:
            return [0, 0, 0, 0, no]
    
    def PRRMethod(self):
        """PRR方法"""
        a, b, c, d = self.a, self.b, self.c, self.d
        cfg = AlgorithmConfig.PRR
        yes, no = DisplayConfig.SIGNAL_YES, DisplayConfig.SIGNAL_NO
        
        try:
            if c != 0 and a + b != 0:
                PRR = (a * (c + d)) / (c * (a + b))
                n = a + b + c + d
                deno = (a + b) * (a + c) * (c + d) * (b + d)
                abso = abs(a * d - b * c)
                numerator = math.pow((abso - (n / 2)), 2) * n
                chi_square = numerator / deno
                
                if a < cfg.MIN_REPORT_COUNT:
                    return [PRR, chi_square, no]
                if PRR >= cfg.PRR_THRESHOLD and chi_square >= cfg.CHI_SQUARE_THRESHOLD:
                    return [PRR, chi_square, yes]
                else:
                    return [PRR, chi_square, no]
            else:
                return [0, 0, no]
        except:
            return [0, 0, no]
    
    def BCPNNMethod(self):
        """BCPNN方法"""
        a, b, c, d = self.a, self.b, self.c, self.d
        cfg = AlgorithmConfig.BCPNN
        yes, no = DisplayConfig.SIGNAL_YES, DisplayConfig.SIGNAL_NO
        
        try:
            C = a + b + c + d
            Cx = a + b
            Cy = a + c
            Cxy = a
            
            γ = cfg.GAMMA_11 * ((C + cfg.ALPHA) * (C + cfg.BETA)) / \
                ((Cx + cfg.ALPHA_1) * (Cy + cfg.BETA_1))
            mid = ((Cxy + cfg.GAMMA_11) * (C + cfg.ALPHA) * (C + cfg.BETA)) / \
                  ((C + γ) * (Cx + cfg.ALPHA_1) * (Cy + cfg.BETA_1))
            IC_avg = math.log(mid, 2)
            
            pre = (C - Cxy + γ - cfg.GAMMA_11) / ((Cxy + cfg.GAMMA_11) * (1 + C + γ))
            p = (C - Cx + cfg.ALPHA - cfg.ALPHA_1) / ((Cx + cfg.ALPHA_1) * (1 + C + cfg.ALPHA))
            end = (C - Cy + cfg.BETA - cfg.BETA_1) / ((Cy + cfg.BETA_1) * (1 + C + cfg.BETA))
            IC_var = 1 / (math.pow(math.log10(2), 2)) * (pre + p + end)
            bcpnn = IC_avg - 2 * math.sqrt(IC_var)
            
            if a >= cfg.MIN_REPORT_COUNT and bcpnn > cfg.IC_THRESHOLD:
                return [bcpnn, yes]
            else:
                return [bcpnn, no]
        except:
            print('Error: division by zero')
            return [0, no]
    
    def YulesQMethod(self):
        """Yule's Q方法"""
        a, b, c, d = self.a, self.b, self.c, self.d
        cfg = AlgorithmConfig.YulesQ
        yes, no = DisplayConfig.SIGNAL_YES, DisplayConfig.SIGNAL_NO
        
        try:
            if a != 0 and b != 0 and c != 0 and d != 0:
                Q = (a * d - b * c) / (a * d + b * c)
                d_sum = 1/a + 1/b + 1/c + 1/d
                SEQ = 0.5 * (1 - Q ** 2) * math.sqrt(d_sum)
                CI_95_min = Q - cfg.Z_SCORE * SEQ
                CI_95_max = Q + cfg.Z_SCORE * SEQ
                
                if a >= cfg.MIN_REPORT_COUNT and CI_95_min > cfg.CI_LOWER_THRESHOLD:
                    return [Q, CI_95_min, CI_95_max, yes]
                else:
                    return [Q, CI_95_min, CI_95_max, no]
            else:
                return [0, 0, 0, no]
        except:
            return [0, 0, 0, no]
    
    def PoissonMethod(self):
        """Poisson方法"""
        a, b, c, d = self.a, self.b, self.c, self.d
        cfg = AlgorithmConfig.Poisson
        yes, no = DisplayConfig.SIGNAL_YES, DisplayConfig.SIGNAL_NO
        
        n = a + b + c + d
        try:
            if n != 0:
                μ = (a + b) * (a + c) / n
                p_less = stats.poisson.cdf(a - 1, μ)
                p = 1 - p_less
                if p < cfg.SIGNIFICANCE_LEVEL:
                    return [p, yes]
                else:
                    return [p, no]
            else:
                return [0, no]
        except:
            return [0, no]
    
    def Chi_squareMethod(self):
        """卡方检验方法"""
        a, b, c, d = self.a, self.b, self.c, self.d
        cfg = AlgorithmConfig.ChiSquare
        yes, no = DisplayConfig.SIGNAL_YES, DisplayConfig.SIGNAL_NO
        
        deno = (a + b) * (a + c) * (c + d) * (b + d)
        try:
            if deno != 0:
                n = a + b + c + d
                abso = abs(a * d - b * c)
                numerator = math.pow((abso - (n / 2)), 2) * n
                chi_square = numerator / deno
                
                if chi_square > cfg.CRITICAL_VALUE:
                    return [chi_square, yes]
                else:
                    return [chi_square, no]
            else:
                return [0, no]
        except:
            return [0, no]
    
    # 差异化信号挖掘方法
    def _differential_ror(self):
        """差异化信号的通用ROR计算"""
        a, b, c, d = self.a, self.b, self.c, self.d
        cfg = AlgorithmConfig.Differential
        yes, no = DisplayConfig.SIGNAL_YES, DisplayConfig.SIGNAL_NO
        
        try:
            if b != 0 and c != 0:
                ROR = (a * d) / (b * c)
                log2_ror = math.log(ROR, 2)
                
                if (a > cfg.MIN_COUNT_A and c > cfg.MIN_COUNT_C and 
                    a + c > cfg.MIN_TOTAL_COUNT):
                    if abs(log2_ror) > cfg.LOG2_ROR_THRESHOLD:
                        return [ROR, log2_ror, yes]
                    else:
                        return [ROR, log2_ror, no]
                return [ROR, log2_ror, no]
            return [0, 0, no]
        except:
            return [0, 0, no]
    
    def RORMethodSex(self):
        """性别差异化ROR方法"""
        return self._differential_ror()
    
    def RORMethodReg(self):
        """地区差异化ROR方法"""
        return self._differential_ror()
    
    def RORMethodAge(self):
        """年龄差异化ROR方法"""
        return self._differential_ror()
    
    def RORMethodIndi(self):
        """适应症差异化ROR方法"""
        return self._differential_ror()