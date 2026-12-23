a = int(input("Enter the starting number : "))
b = int(input("Enter the last number : "))

for i in range(a,b+1):
    if i == b:
        print(i)
        break
    print(i,end=",")

a = input("Press enter to exit")