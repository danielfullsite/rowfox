// Exact signed fixed-point decimal. 108 decimal digits of capacity, 30
// fractional digits. Input has <=60 integer digits; 100M rows add <=8
// integer digits, so totals and pair differences fit without rounding.
struct FixedDecimal {
    static constexpr uint32_t base=1000000000;
    std::array<uint32_t,12> limbs{};
    bool negative=false;
    unsigned frac=0;
    bool zero()const {for(auto v:limbs)if(v)return false;return true;}
    static FixedDecimal parse(View s){
        FixedDecimal x;size_t i=0;
        if(i<s.size()&&(s[i]=='+'||s[i]=='-'))x.negative=s[i++]=='-';
        char digits[90];size_t n=0,whole=0;
        while(i<s.size()&&s[i]>='0'&&s[i]<='9'){
            if(++whole>60)throw std::runtime_error("decimal integer bound");
            digits[n++]=s[i++];
        }
        if(!whole)throw std::runtime_error("invalid decimal");
        if(i<s.size()&&s[i]=='.'){
            ++i;while(i<s.size()&&s[i]>='0'&&s[i]<='9'){
                if(++x.frac>30)throw std::runtime_error("decimal fractional bound");
                digits[n++]=s[i++];
            }
            if(!x.frac)throw std::runtime_error("invalid decimal fraction");
        }
        if(i!=s.size())throw std::runtime_error("invalid decimal");
        for(unsigned j=x.frac;j<30;++j)digits[n++]='0';
        size_t at=0;while(n){
            size_t begin=n>9?n-9:0;uint32_t v=0;
            for(size_t j=begin;j<n;++j)v=v*10+uint32_t(digits[j]-'0');
            x.limbs[at++]=v;n=begin;
        }
        if(x.zero())x.negative=false;
        return x;
    }
    int magnitude(const FixedDecimal& b)const{
        for(size_t i=limbs.size();i-->0;){
            if(limbs[i]<b.limbs[i])return -1;
            if(limbs[i]>b.limbs[i])return 1;
        }
        return 0;
    }
    void subtract_abs(const FixedDecimal& b){
        int64_t borrow=0;
        for(size_t i=0;i<limbs.size();++i){
            int64_t v=int64_t(limbs[i])-b.limbs[i]-borrow;
            if(v<0){v+=base;borrow=1;}else borrow=0;
            limbs[i]=uint32_t(v);
        }
        if(borrow)throw std::runtime_error("decimal underflow");
    }
    void add(const FixedDecimal& b){
        const unsigned precision=std::max(frac,b.frac);
        if(negative==b.negative){
            uint64_t carry=0;
            for(size_t i=0;i<limbs.size();++i){
                uint64_t v=uint64_t(limbs[i])+b.limbs[i]+carry;
                limbs[i]=uint32_t(v%base);carry=v/base;
            }
            if(carry)throw std::runtime_error("decimal total overflow");
        }else if(magnitude(b)>=0)subtract_abs(b);
        else{FixedDecimal v=b;v.subtract_abs(*this);*this=v;}
        frac=precision;if(zero())negative=false;
    }
    bool equal(const FixedDecimal& b)const{return negative==b.negative&&limbs==b.limbs;}
    bool differs(const FixedDecimal& b,const FixedDecimal& tolerance)const{
        if(tolerance.zero())return !equal(b);
        FixedDecimal d=*this,v=b;if(!v.zero())v.negative=!v.negative;d.add(v);
        return d.magnitude(tolerance)>0;
    }
    std::string scaled_integer()const{
        size_t i=limbs.size();while(i&&limbs[i-1]==0)--i;
        if(!i)return "0";
        std::string s=(negative?"-":"")+std::to_string(limbs[--i]);
        while(i){auto v=std::to_string(limbs[--i]);s.append(9-v.size(),'0');s+=v;}
        return s;
    }
};
