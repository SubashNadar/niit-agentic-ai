"""Sample file for improve / best_practices actions."""

def f(x):
    r=[]
    for i in range(len(x)):
        if x[i]%2==0:
            r.append(x[i]*2)
        else:
            r.append(x[i])
    return r

print(f([1,2,3,4,5,6]))
